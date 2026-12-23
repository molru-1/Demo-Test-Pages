"""10만 개 시험 데이터 만들기: 가짜 영상 60개(정답) + 한국어 위키백과 문서 99,940개(방해꾼).

위키백과(CC BY-SA 3.0 / GFDL, Hugging Face wikimedia/wikipedia 20231101.ko)를 영상 정보처럼 바꾼다:
제목 → title, 첫 문단 → description, channel = "위키백과". 실제 유튜브 영상이 아니라 '비슷한 말이 많은 한국어 글 뭉치'로만 쓴다.
  curl -L -o data/external/kowiki-00002.parquet https://huggingface.co/datasets/wikimedia/wikipedia/resolve/main/20231101.ko/train-00002-of-00003.parquet
  .venv/bin/python data/make_100k.py
결과: data/external/videos_100k.json (git에 올리지 않음)
"""
import json
import random
import sys
from pathlib import Path

import pyarrow.parquet as pq

HERE = Path(__file__).parent
TOTAL = int(sys.argv[1]) if len(sys.argv) > 1 else 100_000  # 예: python data/make_100k.py 10000

base = json.loads((HERE / "videos.sample.json").read_text(encoding="utf-8"))["videos"]
rows = pq.read_table(HERE / "external" / "kowiki-00002.parquet", columns=["id", "title", "text"]).to_pylist()
rows = [r for r in rows if len(r["text"]) >= 80 and "동음이의" not in r["title"] and "목록" not in r["title"]]
random.Random(21).shuffle(rows)
wiki = []
for r in rows[: TOTAL - len(base)]:
    first = r["text"].split("\n")[0].strip()
    wiki.append({"video_id": f"w{r['id']}", "title": r["title"], "channel": "위키백과", "description": first[:300], "tags": []})
out = HERE / "external" / f"videos_{TOTAL // 1000}k.json"
out.write_text(json.dumps({"_note": "시험용: 가짜 영상 60개 + 한국어 위키백과(CC BY-SA 3.0) 문서. 메인에 넣지 않음.", "videos": base + wiki}, ensure_ascii=False), encoding="utf-8")
print(len(base) + len(wiki), "개 →", out)
