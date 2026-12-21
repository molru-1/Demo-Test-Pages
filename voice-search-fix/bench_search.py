"""검색 1회가 쓰는 자원 재기: 서버처럼 모델·색인을 띄워 둔 뒤, 시험지 질문을 여러 번 검색한다.

  .venv/bin/python bench_search.py --preset light --videos data/external/videos_10k.json

재는 것(방식별, 질문 1개당): 응답 시간, 검색 프로세스 CPU 시간(모든 스레드), DB 컨테이너 CPU 시간,
단계별 시간(BM25·벡터·리랭크). 그리고 띄워 둔 상태의 메모리(프로세스 RSS, DB 컨테이너).
맥 GPU(jina)로 계산하는 시간은 프로세스 CPU 시간에 들어가지 않는다.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import time
from pathlib import Path

import psutil
from dotenv import load_dotenv

from eval import PRESETS

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")  # DB 호출 때 경고가 쏟아지는 것을 막음
HERE = Path(__file__).parent
DB = "voice-search-db"


def db_cpu_us() -> int:
    out = subprocess.run(["docker", "exec", DB, "cat", "/sys/fs/cgroup/cpu.stat"], capture_output=True, text=True).stdout
    return int(out.split()[1])  # usage_usec


def db_mem() -> str:
    return subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", DB], capture_output=True, text=True).stdout.split("/")[0].strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", choices=list(PRESETS), required=True)
    ap.add_argument("--videos", default=str(HERE / "data" / "videos.sample.json"))
    ap.add_argument("--rounds", type=int, default=3)
    a = ap.parse_args()
    load_dotenv(HERE / ".env")
    os.environ.update(PRESETS[a.preset])
    from core.hybrid import HybridSearch
    from core.models import Embedder, Reranker
    from core.search import SearchIndex, load_videos

    me = psutil.Process()
    rss0 = me.memory_info().rss
    videos = load_videos(a.videos)
    qs = [q["q"] for q in json.loads((HERE / "data" / "eval_questions.sample.json").read_text(encoding="utf-8"))["questions"]]
    mem = SearchIndex(videos)
    rss_mem = me.memory_info().rss
    h = HybridSearch(os.environ["DATABASE_URL"], Embedder(), Reranker(), cache_dir=str(HERE / "data" / "external" / "emb_cache"))
    h.build(videos)
    for m in ("bm25", "vector", "hybrid"):
        h.search("준비 운동", 5, m, m == "hybrid")  # 예열(모델 첫 호출)
    rss_ready = me.memory_info().rss
    print(f"영상 {len(videos)}개, 프리셋 {a.preset}, 질문 {len(qs)}개 × {a.rounds}회")
    print(f"메모리: 시작 {rss0 / 2**20:.0f}MB → 메모리 BM25 색인 후 {rss_mem / 2**20:.0f}MB → 모델·DB 연결 후 {rss_ready / 2**20:.0f}MB, DB 컨테이너 {db_mem()}")
    print("| 방식 | 응답 중앙값 ms | p95 ms | 프로세스 CPU ms/회 | DB CPU ms/회 | BM25 ms | 벡터 ms | 리랭크 ms | 측정 후 RSS MB |")
    print("|---|---|---|---|---|---|---|---|---|")
    modes = [("메모리 BM25", None, False), ("Postgres BM25", "bm25", False), ("벡터", "vector", False), ("하이브리드", "hybrid", False)]
    if h.reranker.enabled:
        modes.append(("하이브리드 + 리랭커", "hybrid", True))
    for label, mode, rr in modes:
        wall, steps = [], {"bm25_ms": [], "vector_ms": [], "rerank_ms": []}
        cpu0, db0 = me.cpu_times(), db_cpu_us()
        for _ in range(a.rounds):
            for q in qs:
                t0 = time.perf_counter()
                if mode is None:
                    mem.search(q, 5)
                else:
                    info = h.search(q, 5, mode, rr)[2]
                    for k in steps:
                        steps[k].append(info[k])
                wall.append((time.perf_counter() - t0) * 1000)
        cpu1, db1 = me.cpu_times(), db_cpu_us()
        n = len(wall)
        cpu_ms = ((cpu1.user - cpu0.user) + (cpu1.system - cpu0.system)) * 1000 / n
        db_ms = (db1 - db0) / 1000 / n
        wall.sort()
        st = [f"{statistics.mean(steps[k]):.1f}" if steps[k] else "—" for k in steps]
        print(f"| {label} | {statistics.median(wall):.1f} | {wall[int(n * .95)]:.1f} | {cpu_ms:.1f} | {db_ms:.2f} | {' | '.join(st)} | {me.memory_info().rss / 2**20:.0f} |")


if __name__ == "__main__":
    main()
