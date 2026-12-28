"""multilingual-e5-small을 numpy로 계산해요. torch(약 300MB)를 넣지 않으려고요."""

import json

import numpy as np

LAYERS, HEADS, DIM = 12, 12, 384
_SCALE = np.float32((DIM / HEADS) ** -0.5)
# 정규분포 꼬리 넓이 근사식(Abramowitz-Stegun 26.2.19, 오차 1.5e-7).
# 맨 앞의 1/2은 계수에 미리 곱했어요
_TAIL = [
    np.float32(d * 2 ** (1 / 16))
    for d in (
        1,
        0.0498673470,
        0.0211410061,
        0.0032776263,
        0.0000380036,
        0.0000488906,
        0.0000053830,
    )
]


def _norm(x, wb):
    x = x - x.mean(-1, keepdims=True)
    return (
        x / np.sqrt((x * x).mean(-1, keepdims=True) + np.float32(1e-12)) * wb[0] + wb[1]
    )


def _gelu(z):
    """z를 고쳐서 돌려준다. exp·erf가 없어 scipy의 erf보다 4배 빠르다."""
    a = np.abs(z)
    y = a * _TAIL[6]
    for d in _TAIL[5:0:-1]:
        y += d
        y *= a
    y += _TAIL[0]
    for _ in range(4):  # 16제곱
        y *= y
    np.divide(a, y, out=y)
    np.maximum(z, np.float32(0), out=z)
    z -= y
    return z


class E5Small:
    def __init__(self, path: str):
        """path: model.safetensors. 단어표(366MB)는 파일에 둔 채 쓰는 줄만 읽는다."""
        with open(path, "rb") as f:
            size = int.from_bytes(f.read(8), "little")
            head = json.loads(f.read(size))
        raw = np.memmap(path, mode="r", offset=8 + size)

        def get(name):
            t = head[name]
            assert t["dtype"] == "F32", name
            a, b = t["data_offsets"]
            return raw[a:b].view(np.float32).reshape(t["shape"])

        def dense(at, *names):  # 여러 개면 옆으로 붙여 곱셈 한 번으로 끝낸다
            w = np.concatenate([get(f"{at}.{n}.weight").T for n in names], 1)
            return np.ascontiguousarray(w), np.concatenate(
                [get(f"{at}.{n}.bias") for n in names]
            )  # 행 순서로 두어야 질문 1개일 때 20% 빠르다

        def norm(at):
            return np.array(get(f"{at}.LayerNorm.weight")), np.array(
                get(f"{at}.LayerNorm.bias")
            )

        self.words = get("embeddings.word_embeddings.weight")
        self.pos = (
            get("embeddings.position_embeddings.weight")
            + get("embeddings.token_type_embeddings.weight")[0]
        )
        self.first = norm("embeddings")
        self.layers = [
            (
                dense(f"{at}.attention.self", "query", "key", "value"),
                dense(f"{at}.attention.output", "dense"),
                norm(f"{at}.attention.output"),
                dense(f"{at}.intermediate", "dense"),
                dense(f"{at}.output", "dense"),
                norm(f"{at}.output"),
            )
            for at in (f"encoder.layer.{i}" for i in range(LAYERS))
        ]

    def vectors(self, batch: list[list[int]]) -> list[np.ndarray]:
        """글마다 토큰 번호 목록 하나를 받아, 글마다 길이가 1인 벡터를 돌려줘요."""
        spans, end = [], 0
        for ids in batch:
            spans.append(slice(end, end := end + len(ids)))
        x = _norm(
            np.concatenate([self.words[ids] + self.pos[: len(ids)] for ids in batch]),
            self.first,
        )
        with np.errstate(
            over="ignore"
        ):  # _gelu의 16제곱이 넘쳐 무한대가 되면 꼬리는 0: 맞는 값이다
            for (w, b), out, norm1, up, down, norm2 in self.layers:
                h = (x @ w + b).reshape(end, 3, HEADS, -1)
                seen = np.empty_like(x)
                for s in spans:
                    q, k, v = h[s].transpose(1, 2, 0, 3)
                    a = q @ k.transpose(0, 2, 1) * _SCALE
                    a = np.exp(a - a.max(-1, keepdims=True))
                    a /= a.sum(-1, keepdims=True)
                    seen[s] = (a @ v).transpose(1, 0, 2).reshape(-1, DIM)
                x = _norm(x + seen @ out[0] + out[1], norm1)
                x = _norm(x + _gelu(x @ up[0] + up[1]) @ down[0] + down[1], norm2)
        means = (x[s].mean(0) for s in spans)
        return [m / np.linalg.norm(m) for m in means]
