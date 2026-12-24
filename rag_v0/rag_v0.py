"""자연어 검색 v0: 영상 메타데이터(I1 초안)를 임베딩해 문장으로 찾는다. 외부 API를 부르지 않는다.

  python rag_v0.py videos.json "지리산 나오는 옛날 영화"   # 검색
  python rag_v0.py videos.json --eval                     # 미니 시험 10문항
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from kiwipiepy import Kiwi
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

MODEL = "intfloat/multilingual-e5-small"
MIN_SIM = 0.82  # 1위 유사도가 이보다 낮으면 "없음". 12/21에 다른 시험지로 정한 값을 그대로 씀
RRF_K = 60
MODES = ("bm25", "vector", "hybrid")
KEEP = {"NNG", "NNP", "NR", "SN", "SL", "SH", "XR", "VV", "VA"}  # 조사·어미는 뺀다
STOP = {"틀", "찾", "보", "보이", "검색", "주", "영상", "동영상", "알리", "하", "있"}  # "틀어줘" 같은 명령 말
kiwi = Kiwi()


def tokens(text: str) -> list[str]:
    return [t.form.lower() for t in kiwi.tokenize(text) if t.tag in KEEP and t.form not in STOP]


def doc_text(v: dict) -> str:
    return " ".join([v["title"], v["channel"]["name"], v["category"], *v["tags"], v["description"]])[:512]


class Search:
    def __init__(self, videos: list[dict]):
        # shortcut: 수집 영상이 모두 processing이라 status를 거르지 않음, 서비스에 옮길 때 published만 남길 것(I1 규칙 1)
        self.videos = videos
        docs = [doc_text(v) for v in videos]
        self.bm25 = BM25Okapi([tokens(d) or ["_"] for d in docs])
        self.model = SentenceTransformer(MODEL, device="cpu")
        # shortcut: 전부 비교하는 검색, 영상이 1만 개를 넘으면 벡터 DB(HNSW)로 바꿀 것
        self.vecs = self.model.encode([f"passage: {d}" for d in docs], normalize_embeddings=True)

    def search(self, q: str, mode: str = "hybrid", k: int = 3) -> tuple[list[dict], float]:
        """(결과 목록, 가장 높은 유사도). 맞는 영상이 없다고 보면 빈 목록."""
        scores = self.bm25.get_scores(tokens(q))
        by_word = [int(i) for i in np.argsort(-scores, kind="stable") if scores[i] > 0]
        if mode == "bm25":
            return [self.videos[i] for i in by_word[:k]], 0.0
        sims = self.vecs @ self.model.encode(f"query: {q}", normalize_embeddings=True)
        by_meaning = [int(i) for i in np.argsort(-sims, kind="stable")]
        best = float(sims.max())
        if best < MIN_SIM:
            return [], best
        if mode == "vector":
            return [self.videos[i] for i in by_meaning[:k]], best
        fused: dict[int, float] = {}
        for ranks in (by_word[:20], by_meaning[:20]):
            for r, i in enumerate(ranks):
                fused[i] = fused.get(i, 0) + 1 / (RRF_K + r + 1)
        return [self.videos[i] for i in sorted(fused, key=fused.get, reverse=True)[:k]], best


def say(hits: list[dict]) -> str:
    """화면 낭독기가 읽을 문장. LLM 없이 검색 결과에 있는 말만 쓴다."""
    if not hits:
        return "찾는 영상이 없습니다."
    return f"{len(hits)}개를 찾았습니다. " + " ".join(f"{n}번, {v['title']}." for n, v in enumerate(hits, 1))


def evaluate(s: Search) -> None:
    questions = json.loads(Path(__file__).with_name("questions.json").read_text(encoding="utf-8"))
    ids = {v["video_id"] for v in s.videos}
    assert all(set(x["expect"]) <= ids for x in questions), "정답 영상이 데이터에 없어요"
    for mode in MODES:
        top1 = top3 = 0
        ms = []
        print(f"\n[{mode}]")
        for x in questions:
            t0 = time.perf_counter()
            hits, best = s.search(x["q"], mode)
            ms.append((time.perf_counter() - t0) * 1000)
            got = [v["video_id"] for v in hits]
            ok1 = got[0] in x["expect"] if got and x["expect"] else not got and not x["expect"]
            ok3 = bool(set(got) & set(x["expect"])) if x["expect"] else not got
            top1, top3 = top1 + ok1, top3 + ok3
            print(f"{'O' if ok1 else '△' if ok3 else 'X'} {x['q']} → {hits[0]['title'][:45] if hits else '없음'} (유사도 {best:.3f})")
        print(f"1위 정답 {top1}/{len(questions)}, 3위 안 {top3}/{len(questions)}, 중앙값 {np.median(ms):.1f}ms")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    index = Search(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    if sys.argv[2] == "--eval":
        evaluate(index)
    else:
        print(say(index.search(sys.argv[2])[0]))
