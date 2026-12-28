import math
import os
import time
from pathlib import Path

import numpy as np
import psycopg
import pytest
from fastapi.testclient import TestClient

from src.config import settings
from src.main import app
from src.modules.search.e5_small import _gelu
from src.modules.search.index import index

MODULES = Path(__file__).parents[1] / "src/modules"
ADD = """
INSERT INTO videos (video_id, origin, title, channel_id, category, status, published_at,
                    duration_ms, has_audio, thumbnail_url, playback_url)
VALUES (%s, 'upload', %s, 1, '음악', %s, now(), 1000, true, 't', 'p')
"""
WORDS = ("비", "김장", "축구")
client = TestClient(app, raise_server_exceptions=False)


def search(q):
    return client.get("/api/v1/search", params={"q": q})


@pytest.fixture
def videos(monkeypatch):
    # 표를 지우고 다시 만들기 때문에 진짜 DB 주소(DATABASE_URL)는 쓰지 않아요.
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL이 없어요")
    monkeypatch.setattr(settings, "database_url", url)
    asked = []

    def embed(text):  # 진짜 모델 대신, 정해 둔 낱말이 있는지로 벡터를 만들어요
        asked.append(text)
        vector = np.zeros(384, np.float32)
        vector[[i for i, word in enumerate(WORDS) if word in text] or [9]] = 1
        return vector / np.linalg.norm(vector)

    monkeypatch.setattr(index, "embed", embed)
    monkeypatch.setattr(index, "model", object())
    monkeypatch.setattr(index, "found", None)
    monkeypatch.setattr(index, "checked", time.monotonic())  # 뒤에서 돌지 않게
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS search_vectors, videos, channels CASCADE")
        for name in ("search", "videos"):  # 배포 때와 같은 순서예요
            conn.execute((MODULES / name / "schema.sql").read_text(encoding="utf-8"))
        conn.execute("INSERT INTO channels (name) VALUES ('소리공방')")
        for row in (
            ("a", "비 오는 날 김장", "published"),
            ("b", "비 소리", "published"),
            ("c", "비 소리 준비 중", "processing"),
        ):
            conn.execute(ADD, row)
        yield conn, asked


def test_not_ready_yet(videos):
    response = search("비")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"


def test_best_first_and_only_published(videos):
    index.refresh()
    body = search("비").json()
    # a는 두 낱말이 섞여서 점수가 0.71이라 0.84에 못 미쳐요. c는 공개 전이에요.
    assert [v["video_id"] for v in body["items"]] == ["b"]
    assert body["items"][0]["score"] == 1
    assert body["items"][0]["channel"]["name"] == "소리공방"
    assert set(body) == {"items", "next_page"} and body["next_page"] is None


def test_nothing_found(videos):
    index.refresh()
    response = search("축구")
    assert response.status_code == 200
    assert response.json()["items"] == []


def test_only_changed_videos_are_computed_again(videos):
    conn, asked = videos
    index.refresh()
    assert len(asked) == 2
    index.refresh()
    assert len(asked) == 2
    conn.execute("UPDATE videos SET title = '김장' WHERE video_id = 'b'")
    index.refresh()
    assert asked[2:] == ["passage: 김장 소리공방  "]


@pytest.mark.parametrize("q", ["", "   ", "가" * 201, "\0"])
def test_wrong_words(q):
    assert search(q).status_code == 422


def test_gelu_matches_the_exact_formula():
    x = np.linspace(-8, 8, 401, dtype=np.float32)
    exact = [v * (1 + math.erf(v / math.sqrt(2))) / 2 for v in x.tolist()]
    with np.errstate(over="ignore"):
        assert np.allclose(_gelu(x.copy()), exact, atol=2e-6)
