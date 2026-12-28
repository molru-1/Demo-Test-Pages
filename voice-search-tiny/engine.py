"""작은 검색 엔진. numpy와 sentencepiece만 쓴다(torch, 형태소 분석기, 검색 DB 없음).

  1. 회차를 말하면(저택의 비밀 21회) 시리즈 이름과 번호로 찾는다.
  2. 글자로 찾는다. 자음·모음으로 풀어 비교해서 오타와 잘못 들은 말도 찾는다. 확실하면 여기서 끝난다.
  3. 글자로 확실하지 않을 때만 작은 모델로 뜻을 비교한다.

  engine = Engine(videos); engine.search("김장 김치 담구는 법")
"""

import difflib
import re
import unicodedata
from itertools import pairwise
from pathlib import Path

import numpy as np
import sentencepiece

MODEL = Path(__file__).parent / "model"
# 글자 쪽 숫자는 시험 질문의 dev 절반으로만 골랐고, MEANING_OK는 팀 검색과 같은 값이다. 고른 과정은 README.md에 있다.
SURE = 0.85  # 글자 점수가 이 값 이상인 영상이 있으면 모델을 쓰지 않는다(0.75~0.9는 dev 점수가 같다)
LETTER_OK = 0.45  # 글자 점수가 이 값 이상이면 결과에 넣는다
MEANING_OK = 0.84  # 뜻 점수가 이 값 이상이면 결과에 넣는다
LETTER_FROM, LETTER_WEIGHT = 0.3, 0.3  # 순서를 정할 때 글자 점수가 0.3을 넘은 만큼에 0.3을 곱해 뜻 점수에 더한다


def jamo(text: str) -> str:
    return unicodedata.normalize("NFD", text)


def flat(text: str) -> str:
    return "".join(text.lower().split())


# ---------- 1. 회차 (팀 레포에 준비한 names.py와 같은 규칙) ----------
SINO = {c: n for n, c in enumerate("일이삼사오육칠팔구", 1)}
TENS = {"열": 10, "스물": 20, "스무": 20, "서른": 30, "마흔": 40, "쉰": 50}
ONES = {"첫": 1, "한": 1, "두": 2, "세": 3, "네": 4, "다섯": 5, "여섯": 6, "일곱": 7, "여덟": 8, "아홉": 9}
DIGITS = "".join(SINO) + "십백"
NUMBER = (
    rf"(?<!\d)\d{{1,4}}|(?<![{DIGITS}])[{DIGITS}]+"
    rf"|(?:(?:{'|'.join(TENS)})\s?)?(?:{'|'.join(ONES)})|{'|'.join(TENS)}"
)
EPISODE = re.compile(
    r"(?P<series>.*?\S)\s*(?!(?:한|두|세|네)\s?편|한강)"
    rf"(?P<number>{NUMBER}|마지막|최신)\s?(?:번째|[회화편부강])차?(?:[를을은는도만]|부터)?(?![가-힣])"
)


def to_int(word: str) -> int | None:
    """'21', '이십일', '스물한'을 모두 21로."""
    word = word.replace(" ", "")
    if word.isdigit():
        return int(word)
    if all(c in DIGITS for c in word):
        total = digit = 0
        for c in word:
            if c in SINO:
                digit = SINO[c]
            else:
                total += (digit or 1) * (10 if c == "십" else 100)
                digit = 0
        return total + digit
    ten = next((t for t in TENS if word.startswith(t)), "")
    return TENS.get(ten, 0) + ONES.get(word.removeprefix(ten), 0) or None


class Episodes:
    def __init__(self, videos: list[dict]):
        self.series: dict[str, dict[int, int]] = {}  # 시리즈 이름 → {회차: 영상 자리}
        for i, v in enumerate(videos):
            if v.get("series_title") and v.get("episode") is not None:
                self.series.setdefault(flat(v["series_title"]), {})[v["episode"]] = i
        self.letters = {jamo(name): name for name in self.series}

    def find(self, words: str) -> list[int] | None:
        """회차를 말한 것이 아니거나 모르는 시리즈면 None. 아는 시리즈인데 그 회차가 없으면 빈 목록."""
        said = EPISODE.search(words)
        if not said:
            return None
        heard = flat(said["series"])
        known = max((n for n in self.series if heard.endswith(n)), key=len, default=None)
        if not known:
            near = difflib.get_close_matches(jamo(heard), self.letters, 1, 0.77)
            if not near:
                return None
            known = self.letters[near[0]]
        episodes = self.series[known]
        number = max(episodes) if said["number"] in ("마지막", "최신") else to_int(said["number"])
        return [episodes[number]] if number in episodes else []


# ---------- 2. 글자 ----------
WORD = re.compile(r"[0-9a-z]+|[가-힣]+")
ASK = re.compile(  # 문장 끝의 '영상 틀어 줘' 같은 부탁하는 말
    r"\s*(?:(?:동?영상|비디오)[을를]?)?\s*좀?\s*"
    r"(?:(?:찾아|틀어|보여|들려|검색해|재생해)\s?(?:줘요?|주세요|봐)?|재생|검색)?[\s.?!]*$"
)
JOSA = re.compile(
    r"(?<=[가-힣]{2})(?:에서|으로|부터|까지|하고|이랑|은|는|이|가|을|를|의|에|로|와|과|도|만|랑)$"
)
FIELDS = {"title": 1.0, "channel": 0.8, "tags": 0.7, "description": 0.35}
CANDIDATES = 60  # 한 낱말마다 자세히 비교할 사전 낱말 수
ROUGH, SIMILAR = 0.25, 0.6  # 자모 3개 묶음이 겹치는 정도, 바꿔야 할 자모로 잰 비슷한 정도


def words_of(text: str) -> list[str]:
    return [JOSA.sub("", w) for w in WORD.findall(text.lower())]


def triples(word: str) -> set[str]:
    s = f"^{jamo(word)}$"
    return {s[i : i + 3] for i in range(len(s) - 2)}


def edits(places: dict[str, int], size: int, other: str) -> int:
    """한 낱말을 other로 바꾸려면 고쳐야 하는 자모 수. Myers(1999)의 방법으로 한 번에 자모 하나씩 비트로 계산한다."""
    full, top = (1 << size) - 1, 1 << (size - 1)
    plus, minus, count = full, 0, size
    for c in other:
        x = places.get(c, 0) | minus
        same = ((((x & plus) + plus) ^ plus) | x) & full
        up, down = minus | (~(same | plus) & full), same & plus
        count += bool(up & top) - bool(down & top)
        up, down = ((up << 1) | 1) & full, (down << 1) & full
        plus, minus = down | (~(same | up) & full), up & same
    return count


class Letters:
    """제목·채널·태그·설명에 나온 낱말 사전. 말한 낱말과 비슷한 사전 낱말을 찾아 그 낱말이 있는 영상에 점수를 준다."""

    def __init__(self, videos: list[dict]):
        self.count = len(videos)
        self.ids: dict[str, int] = {}
        rows = []
        for i, v in enumerate(videos):
            best: dict[str, float] = {}
            for field, weight in FIELDS.items():
                text = v.get(field) or ""
                found = words_of(" ".join(text) if isinstance(text, list) else text)
                if field != "description":  # '홈 트레이닝'을 '홈트레이닝'으로 말해도 찾게 붙인 말도 넣는다
                    found += [a + b for a, b in pairwise(found)]
                for w in found:
                    best[w] = max(best.get(w, 0), weight)
            rows += [(self.ids.setdefault(w, len(self.ids)), i, x) for w, x in best.items()]
        rows.sort()
        table = np.array(rows, dtype=[("word", "i4"), ("video", "i4"), ("weight", "f4")])
        self.videos, self.weights = table["video"].copy(), table["weight"].copy()
        size = len(self.ids)
        self.start = np.searchsorted(table["word"], np.arange(size + 1))
        self.rare = np.log(1 + self.count / np.maximum(1, np.diff(self.start))).astype("f4")

        self.jamo = [jamo(w) for w in self.ids]
        self.triples: dict[str, int] = {}
        pairs, sizes = [], []
        for i, w in enumerate(self.ids):
            parts = triples(w)
            sizes.append(len(parts))
            pairs += [(self.triples.setdefault(t, len(self.triples)), i) for t in parts]
        pairs = np.array(sorted(pairs), "i4").reshape(-1, 2)
        self.sizes = np.array(sizes, "f4")
        self.with_triple = pairs[:, 1].copy()
        self.triple_start = np.searchsorted(pairs[:, 0], np.arange(len(self.triples) + 1))

    def similar(self, word: str) -> tuple[np.ndarray, np.ndarray]:
        """비슷한 사전 낱말의 번호와 비슷한 정도(같으면 1)."""
        parts = triples(word)
        lists = [
            self.with_triple[self.triple_start[t] : self.triple_start[t + 1]]
            for t in (self.triples.get(p) for p in parts)
            if t is not None
        ]
        if not lists:
            return np.empty(0, int), np.empty(0, "f4")
        shared = np.bincount(np.concatenate(lists), minlength=len(self.sizes))
        rough = 2 * shared / (self.sizes + len(parts))
        near = np.flatnonzero(rough >= ROUGH)
        if len(near) > CANDIDATES:
            near = near[np.argpartition(-rough[near], CANDIDATES)[:CANDIDATES]]
        letters = jamo(word)
        places: dict[str, int] = {}
        for i, c in enumerate(letters):
            places[c] = places.get(c, 0) | 1 << i
        size = len(letters)
        score = np.array(
            [1 - edits(places, size, self.jamo[i]) / max(size, len(self.jamo[i])) for i in near], "f4"
        )
        return near[score >= SIMILAR], score[score >= SIMILAR]

    def scores(self, text: str) -> np.ndarray:
        """영상마다 0~1. 말한 낱말이 모두 제목에 그대로 있으면 1."""
        total, full = np.zeros(self.count, "f4"), 0.0
        said = words_of(ASK.sub("", text)) or words_of(text)
        said = [w for w in said if len(w) > 1 or w.isdigit()] or said
        for word in said + [a + b for a, b in pairwise(said)]:
            near, score = self.similar(word)
            rare = float(self.rare[near[score.argmax()]]) if len(near) else float(np.log(1 + self.count))
            best = np.zeros(self.count, "f4")
            for i, s in zip(near, score):
                rows = slice(self.start[i], self.start[i + 1])
                np.maximum.at(best, self.videos[rows], self.weights[rows] * s)
            total += rare * best
            full += rare
        return total / full if full else total


# ---------- 3. 뜻 ----------
class Meaning:
    """multilingual-e5-small을 numpy로 계산한다. 모델 파일은 make_model.py가 정확도 손실 없이 470MB에서 51MB로 줄인 것이다."""

    HEADS, DIM = 12, 384

    def __init__(self, folder: Path = MODEL):
        self.tokens = sentencepiece.SentencePieceProcessor(model_file=str(folder / "tokens.model"))
        with np.load(folder / "model.npz") as f:
            self.words, self.step = f["words"], f["step"]  # 토큰 벡터는 int8, 쓸 때만 원래 크기로
            self.place = f["place"].astype("f4")
            self.first = (f["first_w"].astype("f4"), f["first_b"].astype("f4"))
            self.layers = [
                {k: f[f"{i}.{k}"].astype("f4") for k in LAYER_PARTS} for i in range(int(f["layers"]))
            ]

    @staticmethod
    def _norm(x, w, b):
        x = x - x.mean(-1, keepdims=True)
        return x / np.sqrt((x * x).mean(-1, keepdims=True) + np.float32(1e-12)) * w + b

    @staticmethod
    def _gelu(z):
        """numpy에 erf가 없어서 근사식(Abramowitz-Stegun 26.2.19, 오차 1.5e-7)을 쓴다."""
        a = np.abs(z)
        y = np.zeros_like(a)
        for d in GELU:
            y = y * a + np.float32(d)
        with np.errstate(over="ignore"):  # 넘쳐서 무한대가 되면 꼬리는 0이라 맞는 값이다
            return np.maximum(z, 0) - a * np.float32(0.5) / y**16

    def vector(self, text: str) -> np.ndarray:
        ids = [0, *(i + 1 if i else 3 for i in self.tokens.encode(text)[:510]), 2]  # 0 시작, 2 끝, 3 모르는 토큰
        x = self.words[ids] * self.step + self.place[: len(ids)]
        x = self._norm(x, *self.first)
        for p in self.layers:
            q, k, v = (x @ p["qkv_w"] + p["qkv_b"]).reshape(len(ids), 3, self.HEADS, -1).transpose(1, 2, 0, 3)
            a = q @ k.transpose(0, 2, 1) / np.float32((self.DIM / self.HEADS) ** 0.5)
            a = np.exp(a - a.max(-1, keepdims=True))
            seen = (a / a.sum(-1, keepdims=True) @ v).transpose(1, 0, 2).reshape(-1, self.DIM)
            x = self._norm(x + seen @ p["out_w"] + p["out_b"], p["norm1_w"], p["norm1_b"])
            h = self._gelu(x @ p["up_w"] + p["up_b"])
            x = self._norm(x + h @ p["down_w"] + p["down_b"], p["norm2_w"], p["norm2_b"])
        mean = x.mean(0)
        return mean / np.linalg.norm(mean)


GELU = (0.0000053830, 0.0000488906, 0.0000380036, 0.0032776263, 0.0211410061, 0.0498673470, 1.0)
LAYER_PARTS = [
    f"{name}_{kind}" for name in ("qkv", "out", "norm1", "up", "down", "norm2") for kind in "wb"
]


class Engine:
    """영상 목록이 바뀌면 새로 만들어서 통째로 바꿔 끼운다. 여러 요청이 같이 써도 된다."""

    def __init__(self, videos: list[dict], vectors: np.ndarray | None = None, meaning: Meaning | None = None):
        """vectors: 전에 만들어 둔 self.vectors. 없으면 영상마다 계산한다."""
        self.videos = videos
        self.meaning = meaning or Meaning()
        self.episodes, self.letters = Episodes(videos), Letters(videos)
        self.vectors = video_vectors(self.meaning, videos) if vectors is None else vectors

    def search(self, text: str, limit: int = 5) -> dict:
        """{"by": 찾은 방법, "results": [{"video_id", "title", "channel", "score"}]}"""
        text = " ".join(text.split())[:200]
        if not WORD.search(text.lower()):
            return {"by": "없음", "results": []}
        found = self.episodes.find(text)
        if found is not None:
            return self._reply("회차", found, dict.fromkeys(found, 1.0))
        letter = self.letters.scores(text)
        if letter.size and letter.max() >= SURE:
            by, score, ok = "글자", letter, letter >= LETTER_OK
        else:
            meaning = self.vectors @ self.meaning.vector("query: " + text)
            by, score = "글자+뜻", meaning + LETTER_WEIGHT * np.maximum(0, letter - LETTER_FROM)
            ok = (letter >= LETTER_OK) | (meaning >= MEANING_OK)
        order = np.flatnonzero(ok)
        order = order[np.argsort(-score[order], kind="stable")[:limit]]
        return self._reply(by, order, score)

    def _reply(self, by, order, score) -> dict:
        rows = [(self.videos[i], score[i]) for i in order]
        return {
            "by": by,
            "results": [
                {"video_id": v["video_id"], "title": v["title"], "channel": v.get("channel", ""), "score": round(float(s), 3)}
                for v, s in rows
            ],
        }


def video_vectors(meaning: Meaning, videos: list[dict]) -> np.ndarray:
    """전체 글 0.75 + 제목 0.25. 설명이 길어도 제목의 뜻이 묻히지 않게 한다."""
    out = np.zeros((len(videos), Meaning.DIM), "f4")
    for i, v in enumerate(videos):
        text = " ".join([v["title"], v.get("channel") or "", " ".join(v.get("tags") or []), v.get("description") or ""])
        out[i] = 0.75 * meaning.vector("passage: " + text[:512]) + 0.25 * meaning.vector("passage: " + v["title"])
    return out
