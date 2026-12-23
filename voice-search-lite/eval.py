"""검색 정확도 측정기: 시험지(질문·정답)로 검색 방식·모델 조합을 비교한다.

  .venv/bin/python eval.py --preset jina     # jina-embeddings-v4 + bge-reranker-v2-m3 (Mac GPU)
  .venv/bin/python eval.py --preset light    # e5-small + mmarco 리랭커 (CPU)
  .venv/bin/python eval.py --preset env      # .env 설정 그대로
지표: top1·top3 = 정답이 1위·3위 안, MRR = 1/정답 순위 평균(5위 밖이면 0), none = 맞는 영상이 없을 때 결과가 비었는지.
기준(M3): 30문항 top1 ≥ 80%, top3 ≥ 90%.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import time
from pathlib import Path

from dotenv import load_dotenv

HERE = Path(__file__).parent
PRESETS = {
    "jina": {"EMBED_PROVIDER": "local", "EMBED_MODEL": "jinaai/jina-embeddings-v4", "EMBED_DIM": "1024",
             "RERANK_PROVIDER": "local", "RERANK_MODEL": "BAAI/bge-reranker-v2-m3", "MODEL_DEVICE": "", "EMBED_DTYPE": "float16", "EMBED_BATCH": "8",
             "SEARCH_MIN_SIM": "0.60"},  # jina v4 기준선: 가짜 영상 60개 시험지로 정함(--sims)
    "light": {"EMBED_PROVIDER": "local", "EMBED_MODEL": "intfloat/multilingual-e5-small", "EMBED_DIM": "",
              "RERANK_PROVIDER": "local", "RERANK_MODEL": "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1", "MODEL_DEVICE": "cpu",
              "SEARCH_MIN_SIM": "0.84"},  # e5-small 기준선: 시험지 2(eval_questions.more.json)의 조정용 절반으로 정함
}
KINDS = ["keyword", "episode", "semantic", "stt"]


def score(ranked: list[str], q: dict) -> tuple[int, int, float]:
    ok = {q["expect"], *q.get("alt", [])}
    pos = next((i for i, v in enumerate(ranked[:5]) if v in ok), None)
    return int(pos == 0), int(pos is not None and pos < 3), (1 / (pos + 1) if pos is not None else 0.0)


TITLES: dict[str, str] = {}


def run(name: str, fn, questions: list[dict]) -> dict:
    rows, ms, misses, none_empty, none_n = [], [], [], 0, 0
    for q in questions:
        t0 = time.perf_counter()
        ranked = fn(q.get("q_search", q["q"]))
        ms.append((time.perf_counter() - t0) * 1000)
        if q["expect"] is None:
            none_n += 1
            none_empty += int(not ranked)
            continue
        t1, t3, rr = score(ranked, q)
        rows.append((q["kind"], t1, t3, rr))
        if not t1:
            got = ", ".join(f"{v}({TITLES.get(v, '')[:14]})" for v in ranked[:3])
            misses.append(f'{q["q"]} → 정답 {q["expect"]}, 나온 것 {got}')
    res = {"name": name, "n": len(rows), "misses": misses,
           "ms_mean": statistics.mean(ms), "ms_p95": sorted(ms)[int(len(ms) * 0.95) - 1],
           "none": f"{none_empty}/{none_n}"}
    for k in ["all", *KINDS]:
        sel = [r for r in rows if k == "all" or r[0] == k]
        if sel:
            res[k] = (sum(r[1] for r in sel) / len(sel), sum(r[2] for r in sel) / len(sel), sum(r[3] for r in sel) / len(sel), len(sel))
    return res


def print_sims(h, questions: list[dict]) -> None:
    """정답 영상의 유사도(낮은 순)와 답 없는 질문의 1위 유사도(높은 순)를 보여 준다. 둘 사이가 기준선 자리."""
    h.min_sim = None
    hit, none = [], []
    for q in questions:
        _, hits, info = h.search(q.get("q_search", q["q"]), 20, "vector", False)
        sim = info["similarity"]
        if q["expect"] is None:
            none.append((max(sim.values(), default=0), q["q"]))
        else:
            ok = [sim[v] for v in {q["expect"], *q.get("alt", [])} if v in sim]
            hit.append((max(ok) if ok else None, sim[hits[0].video_id] if hits else 0, q["q"]))
    found = sorted(x for x in hit if x[0] is not None)
    print(f"\n정답 영상 유사도 (낮은 순, 20위 안에 든 {len(found)}/{len(hit)}개):")
    for s, top, q in found[:8]:
        print(f"  {s:.4f}  (1위 {top:.4f})  {q}")
    print("답 없는 질문의 1위 유사도 (높은 순):")
    for s, q in sorted(none, reverse=True):
        print(f"  {s:.4f}  {q}")
    if found and none:
        lo, hi = found[0][0], max(n[0] for n in none)
        print(f"\n정답 최저 {lo:.4f} / 답 없음 최고 {hi:.4f} → " + (f"둘 사이에 기준선을 두면 둘 다 맞음 (예: {(lo + hi) / 2:.3f})" if lo > hi else "겹침: 기준선을 올리면 정답도 잃음"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", choices=["jina", "light", "env"], default="env")
    ap.add_argument("--videos", default=str(HERE / "data" / "videos.sample.json"))
    ap.add_argument("--questions", default=str(HERE / "data" / "eval_questions.sample.json"))
    ap.add_argument("--no-memory", action="store_true", help="메모리 BM25·Postgres BM25 줄은 건너뛰기")
    ap.add_argument("--intent", action="store_true", help="검색 전에 명령·검색 판단(core/intent)으로 검색어를 정리('이십일 회'→'21회', '틀어줘' 빼기)")
    ap.add_argument("--fresh", action="store_true", help="저장된 임베딩을 쓰지 않고 새로 계산(색인 시간·자원 측정용)")
    ap.add_argument("--sims", action="store_true", help="기준선(SEARCH_MIN_SIM)을 정하려고 정답·답 없는 질문의 벡터 유사도만 출력")
    ap.add_argument("--only", default="", help="이 방식만: memory,bm25,vector,hybrid,rerank 중 쉼표로")
    a = ap.parse_args()
    load_dotenv(HERE / ".env")
    os.environ.update(PRESETS.get(a.preset, {}))

    from core.hybrid import HybridSearch
    from core.models import Embedder, Reranker
    from core.search import SearchIndex, load_videos

    t0 = time.perf_counter()
    videos = load_videos(a.videos)
    TITLES.update({v["video_id"]: v.get("title", "") for v in videos})
    questions = json.loads(Path(a.questions).read_text(encoding="utf-8"))["questions"]
    if a.intent:
        from core.intent import parse

        def clean(q: str) -> str:
            s = parse(q).search
            return s.query if s and s.query else q
        questions = [{**q, "q_search": clean(q["q"])} for q in questions]
    only = set(filter(None, a.only.split(",")))
    want = lambda k: not only or k in only
    results = []
    if not a.no_memory and want("memory"):
        mem = SearchIndex(videos)
        print(f"메모리 BM25 색인 {time.perf_counter() - t0:.1f}s", flush=True)
        results.append(run("메모리 BM25 (kiwi)", lambda q: [h.video_id for h in mem.search(q, 5)[1]], questions))

    dsn = os.getenv("DATABASE_URL")
    if dsn:
        t0 = time.perf_counter()
        emb, rr = Embedder(), Reranker()
        print(f"Postgres 색인 시작 ({len(videos)}개)", flush=True)
        h = HybridSearch(dsn, emb, rr, cache_dir=None if a.fresh else str(HERE / "data" / "external" / "emb_cache"))
        h.build(videos)
        print(f"모델 {emb.name} / {rr.name} 색인까지 {time.perf_counter() - t0:.1f}s", flush=True)
        h.search("준비 운동", 5)  # 첫 호출(모델 예열)은 시간에서 뺀다
        if a.sims:
            return print_sims(h, questions)
        modes = [("Postgres BM25 (Lindera)", "bm25", False)] if not a.no_memory and want("bm25") else []
        if emb.enabled:
            modes += [m for k, m in [("vector", (f"벡터 ({emb.model})", "vector", False)), ("hybrid", ("하이브리드 RRF", "hybrid", False))] if want(k)]
        if rr.enabled and want("rerank"):
            modes += [(f"하이브리드 + 리랭커 ({rr.model})", "hybrid", True)]
        for label, mode, use_rr in modes:
            results.append(run(label, lambda q, m=mode, u=use_rr: [x.video_id for x in h.search(q, 5, m, u)[1]], questions))

    print(f"\n{'[검색 전 판단(intent)으로 검색어 정리] ' if a.intent else ''}시험지 {len(questions)}문항 (답 있는 것 {results[0]['n']}, 없는 것 {results[0]['none'].split('/')[1]}), 영상 {len(videos)}개, 프리셋 {a.preset}\n")
    print("| 방식 | top1 | top3 | MRR | 키워드 top1 | 회차 top1 | 뜻 top1 | STT오류 top1 | 없음→빈 결과 | 평균 ms | p95 ms |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    pct = lambda x: f"{x * 100:.0f}%"
    for r in results:
        al = r["all"]
        by = " | ".join(pct(r[k][0]) if k in r else "-" for k in KINDS)
        print(f"| {r['name']} | {pct(al[0])} | {pct(al[1])} | {al[2]:.2f} | {by} | {r['none']} | {r['ms_mean']:.0f} | {r['ms_p95']:.0f} |")
    for r in results:
        print(f"\n### {r['name']}: 1위가 틀린 질문 {len(r['misses'])}개")
        for m in r["misses"]:
            print(f"- {m}")


if __name__ == "__main__":
    main()
