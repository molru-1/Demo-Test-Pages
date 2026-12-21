"""검색 색인을 만든다. 서버를 켜기 전에 한 번, 영상 목록이나 임베딩 모델이 바뀔 때마다 돌린다.

    .venv/bin/python build_index.py                # VIDEOS_JSON(없으면 샘플)으로
    .venv/bin/python build_index.py videos.json    # 파일을 직접 지정

같은 목록·모델이면 다시 만들지 않는다("kept"). 배포 순서: 이 명령 → 서버 켜기.
"""
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

HERE = Path(__file__).parent
load_dotenv(HERE / ".env")

from core.hybrid import HybridSearch  # noqa: E402
from core.models import get_embedder, get_reranker  # noqa: E402
from core.search import load_videos  # noqa: E402

dsn = os.getenv("DATABASE_URL", "").strip()
if not dsn:
    sys.exit("DATABASE_URL이 없어요. 메모리 BM25는 색인을 따로 만들 필요가 없어요.")
path = sys.argv[1] if len(sys.argv) > 1 else os.getenv("VIDEOS_JSON", HERE / "data" / "videos.sample.json")
videos = load_videos(path)
t0 = time.perf_counter()
result = HybridSearch(dsn, get_embedder(), get_reranker(), cache_dir=os.getenv("EMB_CACHE_DIR") or None).build(videos)
print(f"{result}: 영상 {len(videos)}개, {time.perf_counter() - t0:.1f}초")
