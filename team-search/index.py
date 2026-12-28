import hashlib
import logging
import os
import threading
import time
from pathlib import Path

import numpy as np
import sentencepiece

from src.db import connect
from src.modules.search.e5_small import E5Small

logger = logging.getLogger("uvicorn.error")
MODEL_DIR = Path(os.environ.get("SEARCH_MODEL_DIR", "/app/model"))
MODEL = "multilingual-e5-small"  # 모델을 바꾸면 벡터를 모두 다시 계산해요
MIN_SCORE = 0.84  # 이보다 낮으면 맞는 영상이 없다고 봐요. 가짜 영상으로 정한 값이에요
LIMIT = 20

VIDEOS = """
SELECT v.video_id, s.text_hash, s.vector,
       left(concat_ws(' ', v.title, c.name, array_to_string(v.tags, ' '),
                      v.description), 512) AS text
FROM videos v JOIN channels c ON c.id = v.channel_id
LEFT JOIN search_vectors s USING (video_id)
WHERE v.status = 'published'
"""
SAVE = """
INSERT INTO search_vectors (video_id, text_hash, vector) VALUES (%s, %s, %s)
ON CONFLICT (video_id) DO UPDATE
SET text_hash = EXCLUDED.text_hash, vector = EXCLUDED.vector
"""


class Index:
    def __init__(self):
        self.model = self.words = self.found = None
        self.checked = 0.0
        self.refreshing = threading.Lock()
        self.computing = threading.Lock()

    def embed(self, text: str) -> np.ndarray:
        ids = self.words.encode(text.strip())[:510]
        # XLM-R 번호: <s>=0, </s>=2, <unk>=3, 나머지는 sentencepiece 번호 + 1
        ids = [0, *(i + 1 if i else 3 for i in ids), 2]
        with self.computing:  # 한 번에 하나씩. 여럿이 같이 계산하면 서로 느려져요
            return self.model.vectors([ids])[0]

    def refresh(self):
        """공개된 영상을 읽고, 벡터가 없는 것만 계산해요. 끝난 것부터 저장해요."""
        if self.model is None:
            name = str(MODEL_DIR / "sentencepiece.bpe.model")
            self.words = sentencepiece.SentencePieceProcessor(model_file=name)
            self.model = E5Small(str(MODEL_DIR / "model.safetensors"))
        vectors = []
        with connect() as conn:
            conn.autocommit = True  # 중간에 꺼져도 끝난 것은 남아요
            rows = conn.execute(VIDEOS).fetchall()
            for row in rows:
                key = f"{MODEL} {row['text']}".encode()
                digest = hashlib.sha256(key).hexdigest()
                if row["text_hash"] == digest:
                    vectors.append(np.frombuffer(row["vector"], "<f4"))
                    continue
                vectors.append(self.embed(f"passage: {row['text']}"))
                data = vectors[-1].astype("<f4").tobytes()
                conn.execute(SAVE, (row["video_id"], digest, data))
        matrix = np.array(vectors, dtype=np.float32).reshape(-1, 384)
        self.found = [row["video_id"] for row in rows], matrix

    def keep_fresh(self):
        """1분에 한 번, 뒤에서 새 영상을 읽어요. 실패하면 있던 것으로 찾아요."""
        if time.monotonic() - self.checked < 60 and self.checked:
            return
        if self.refreshing.acquire(blocking=False):
            self.checked = time.monotonic()
            threading.Thread(target=self._refresh, daemon=True).start()

    def _refresh(self):
        try:
            self.refresh()
        except Exception:
            logger.exception("검색을 준비하지 못했어요")
        finally:
            self.refreshing.release()

    def search(self, words: str) -> list[tuple[str, float]] | None:
        """(video_id, 점수)를 잘 맞는 순서로. 아직 준비 중이면 None."""
        self.keep_fresh()
        if self.found is None:
            return None
        ids, matrix = self.found
        scores = matrix @ self.embed(f"query: {words}")
        best = np.argsort(-scores)[:LIMIT]
        return [(ids[i], float(scores[i])) for i in best if scores[i] >= MIN_SCORE]


index = Index()
