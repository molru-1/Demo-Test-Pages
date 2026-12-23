"""영상 메타데이터 키워드 검색 (BM25 + 한국어 형태소 분석).

메인 저장소에 옮길 때는 이 파일을 그대로 가져가고, 영상 목록만
DB(혜성 I1 형식)에서 읽어 SearchIndex에 넘기면 된다.
"""
from __future__ import annotations

import difflib
import json
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from rank_bm25 import BM25Okapi

from .intent import _kiwi, parse  # 분석기는 하나를 같이 쓴다(하나에 약 500MB)

# 검색어로 쓰지 않는 품사: 조사·어미·문장부호 등. 명사·숫자·외국어·동사 어간만 남긴다.
_KEEP_TAGS = {"NNG", "NNP", "NNB", "NR", "SN", "SL", "SH", "XR", "VV", "VA"}
# "틀어줘", "찾아 줘", "보여 줘" 같은 명령 말과 너무 흔한 말은 검색에 쓰지 않는다.
_STOPWORDS = {"틀", "찾", "보", "보이", "검색", "검색하", "주", "영상", "동영상", "거", "것", "좀", "하", "있"}

# 제목·채널은 설명보다 중요하므로 토큰을 몇 번 더 넣어 가중치를 준다.
_FIELD_WEIGHTS = {"title": 3, "channel": 2, "tags": 2, "description": 1}


def tokenize(text: str) -> list[str]:
    out = []
    for t in _kiwi.tokenize(text or ""):
        if t.tag in _KEEP_TAGS and t.form not in _STOPWORDS:
            out.append(t.form.lower())
    return out


@dataclass
class SearchHit:
    rank: int
    video_id: str
    title: str
    channel: str
    score: float


def find_episode(videos: list[dict], q: str) -> tuple[list[SearchHit] | None, set[str]]:
    """말에 작품과 회차가 있으면 I1의 series_title·episode로 비교한다. 문장 유사도로는 21회와 22회를 구별하지 못한다.

    (맞는 영상, 뺄 영상 ID). 아는 작품이면 그 회차만(없으면 빈 목록), 모르는 작품이면 None과 다른 작품의 회차 영상들.
    """
    s = parse(q).search
    series, ep = (s.slots.get("series"), s.slots.get("episode")) if s else (None, None)
    if not series or not ep:
        return None, set()
    flat = lambda t: "".join(t.lower().split())  # noqa: E731  '왕의정원' = '왕의 정원'
    said = flat(series)
    eps = [(flat(v["series_title"]), v) for v in videos if v.get("series_title") and v.get("episode") is not None]
    names = {n for n, _ in eps}
    jamo = {unicodedata.normalize("NFD", n): n for n in names}  # STT 오류는 자음·모음으로 풀어 비교한다: '닥터 한을' = '닥터 하늘'
    same = ({said} & names or {n for n in names if n in said or said in n}
            or {jamo[n] for n in difflib.get_close_matches(unicodedata.normalize("NFD", said), jamo, 1, 0.77)})
    if not same:
        return None, {v["video_id"] for _, v in eps}
    found = [v for n, v in eps if n in same]
    if isinstance(ep, str):  # 마지막·최신
        ep = max(v["episode"] for v in found)
    return [SearchHit(i, v["video_id"], v.get("title", ""), v.get("channel", ""), 1.0)
            for i, v in enumerate((v for v in found if v["episode"] == ep), 1)], set()


class SearchIndex:
    def __init__(self, videos: list[dict]):
        self.videos = videos
        docs = []
        for v in videos:
            toks: list[str] = []
            for field, w in _FIELD_WEIGHTS.items():
                value = v.get(field) or ""
                if isinstance(value, list):
                    value = " ".join(value)
                toks += tokenize(value) * w
            docs.append(toks or ["_"])
        self.bm25 = BM25Okapi(docs or [["_"]])  # 공개된 영상이 아직 없어도 서버는 켜진다

    def search(self, q: str, k: int = 5) -> tuple[list[str], list[SearchHit]]:
        q_toks = tokenize(q)
        exact, skip = find_episode(self.videos, q)
        if exact is not None:
            return q_toks, exact[:k]
        if not q_toks:
            return q_toks, []
        scores = self.bm25.get_scores(q_toks)
        order = sorted(range(len(self.videos)), key=lambda i: scores[i], reverse=True)
        hits = []
        for i in order:
            if scores[i] <= 0 or len(hits) >= k:  # 겹치는 말이 하나도 없으면 결과로 내지 않는다
                break
            v = self.videos[i]
            if v["video_id"] in skip:
                continue
            hits.append(SearchHit(len(hits) + 1, v["video_id"], v.get("title", ""), v.get("channel", ""), round(float(scores[i]), 4)))
        return q_toks, hits


def from_i1(videos: list[dict]) -> list[dict]:
    """I1 형식(channel이 {id, handle, name})을 검색용 필드로 바꾼다. published가 아닌 영상은 뺀다(I1 규칙 1).

    channel이 글자인 항목은 이미 검색용 형식(샘플·시험 데이터)이라 그대로 둔다.
    """
    out = []
    for v in videos:
        if not isinstance(v.get("channel"), dict):
            out.append(v)
        elif v["status"] == "published":  # status가 없으면 KeyError: 공개 여부를 모르는 영상을 내보내지 않는다
            out.append({"video_id": v["video_id"], "title": v["title"], "channel": v["channel"]["name"],
                        "description": v["description"], "series_title": v.get("series_title"), "episode": v.get("episode"),
                        "tags": list(dict.fromkeys([*v["tags"], v["category"]]))})  # 장르가 category로 옮겨져서 함께 찾는다
    return out


def load_videos(path: str | Path) -> list[dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    videos = data["videos"] if isinstance(data, dict) else data
    for v in videos:
        if "video_id" not in v:
            raise ValueError(f"video_id가 없는 항목이 있어요: {v}")
    return from_i1(videos)


def timed_search(index: SearchIndex, q: str, k: int):
    t0 = time.perf_counter()
    q_toks, hits = index.search(q, k)
    return q_toks, hits, round((time.perf_counter() - t0) * 1000, 2)
