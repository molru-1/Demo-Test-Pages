"""multilingual-e5-small(470MB)에서 검색에 쓰는 부분만 골라 model/ 폴더(약 50MB)를 만든다. 학습은 하지 않는다.

  python make_model.py <model.safetensors와 sentencepiece.bpe.model이 있는 폴더>

줄이는 방법: 한국어·영어가 아닌 토큰을 버리고, 토큰 벡터는 int8로, 나머지 숫자는 float16으로 적는다.
원본: https://huggingface.co/intfloat/multilingual-e5-small (MIT)
"""

import json
import re
import sys
from pathlib import Path

import numpy as np
import sentencepiece

from engine import MODEL

LAYERS = 12
HANGUL = re.compile(r"▁?[가-힣ㄱ-ㅣ]+")
ASCII = re.compile(r"▁?[\x21-\x7e]*")
COMMON = 60_000  # 토큰은 많이 쓰는 순서로 번호가 붙어 있다. 영어·숫자는 이 번호까지만 남긴다


def split_file(data: bytes) -> tuple[list[bytes], bytes]:
    """토큰 파일(protobuf)을 토큰 조각들과 나머지 설정으로 나눈다. 1번 칸이 토큰이다."""

    def number(at):
        value = shift = 0
        while True:
            byte = data[at]
            value |= (byte & 127) << shift
            shift, at = shift + 7, at + 1
            if byte < 128:
                return value, at

    pieces, rest, at = [], b"", 0
    while at < len(data):
        start = at
        tag, at = number(at)
        kind = tag & 7
        if kind == 2:
            size, at = number(at)
            at += size
        elif kind == 0:
            _, at = number(at)
        else:
            at += {5: 4, 1: 8}[kind]
        if tag >> 3 == 1:
            pieces.append(data[start:at])
        else:
            rest += data[start:at]
    return pieces, rest


def main(source: Path, target: Path = MODEL):
    target.mkdir(exist_ok=True)
    tokens = str(source / "sentencepiece.bpe.model")
    pieces, rest = split_file(Path(tokens).read_bytes())
    names = sentencepiece.SentencePieceProcessor(model_file=tokens)
    assert len(pieces) == names.get_piece_size()
    keep = [
        i
        for i in range(len(pieces))
        if i < 3  # 모르는 토큰, 시작, 끝
        or HANGUL.fullmatch(names.id_to_piece(i))
        or ASCII.fullmatch(names.id_to_piece(i)) and (i < COMMON or len(names.id_to_piece(i)) < 3)
        or i < COMMON and len(names.id_to_piece(i)) == 1  # 자주 쓰는 기호
    ]
    (target / "tokens.model").write_bytes(b"".join(pieces[i] for i in keep) + rest)

    with open(source / "model.safetensors", "rb") as f:
        size = int.from_bytes(f.read(8), "little")
        head = json.loads(f.read(size))
    raw = np.memmap(source / "model.safetensors", mode="r", offset=8 + size)

    def get(name):
        assert head[name]["dtype"] == "F32", name
        a, b = head[name]["data_offsets"]
        return raw[a:b].view("f4").reshape(head[name]["shape"])

    rows = [0, 1, 2, 3, *(i + 1 for i in keep[3:])]  # 0 시작, 1 빈칸, 2 끝, 3 모르는 토큰
    words = get("embeddings.word_embeddings.weight")[rows]
    step = np.abs(words).max(0) / 127
    out = {
        "words": np.round(words / step).astype("i1"),
        "step": step,
        "place": get("embeddings.position_embeddings.weight") + get("embeddings.token_type_embeddings.weight")[0],
        "first_w": get("embeddings.LayerNorm.weight"),
        "first_b": get("embeddings.LayerNorm.bias"),
        "layers": np.int32(LAYERS),
    }
    for i in range(LAYERS):
        at = f"encoder.layer.{i}"
        for name, sources in {
            "qkv": [f"attention.self.{x}" for x in ("query", "key", "value")],
            "out": ["attention.output.dense"],
            "norm1": ["attention.output.LayerNorm"],
            "up": ["intermediate.dense"],
            "down": ["output.dense"],
            "norm2": ["output.LayerNorm"],
        }.items():
            out[f"{i}.{name}_w"] = np.concatenate([get(f"{at}.{s}.weight").T for s in sources], -1)
            out[f"{i}.{name}_b"] = np.concatenate([get(f"{at}.{s}.bias") for s in sources])
    np.savez(target / "model.npz", **{k: v if v.dtype != "f4" or k == "step" else np.ascontiguousarray(v).astype("f2") for k, v in out.items()})
    print(f"토큰 {len(pieces):,}개 → {len(keep):,}개, 파일 {sum(p.stat().st_size for p in target.iterdir()) / 1e6:.1f}MB")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
