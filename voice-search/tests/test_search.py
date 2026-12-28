"""완료 기준: 영상 찾는 문장 3개가 올바른 영상을 1순위로 찾는다 (+ 규격 확인)."""
import os
import sys
from pathlib import Path

from dotenv import dotenv_values

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_DSN = os.getenv("DATABASE_URL") or dotenv_values(Path(__file__).resolve().parents[1] / ".env").get("DATABASE_URL")
os.environ["DATABASE_URL"] = ""  # 기본 테스트는 .env와 상관없이 메모리 BM25로 (빈 값은 load_dotenv가 덮어쓰지 않음)
from app import app  # noqa: E402

client = TestClient(app)


@pytest.mark.parametrize("q, expected", [
    ("집밥연구소 김장 영상 틀어줘", "v1"),
    ("저택의 비밀 21회 찾아 줘", "v4"),
    ("바다 소리 들려줘", "v3"),
])
def test_top1(q, expected):
    r = client.post("/api/search", json={"q": q})
    assert r.status_code == 200
    assert r.json()["results"][0]["video_id"] == expected


def test_no_overlap_returns_empty():
    r = client.post("/api/search", json={"q": "우주 로켓 발사"})
    assert r.json()["results"] == []


def test_empty_query_rejected():
    assert client.post("/api/search", json={"q": ""}).status_code == 422


def test_stt_off_by_default(monkeypatch):
    monkeypatch.delenv("STT_ENGINE", raising=False)
    r = client.post("/api/stt", files={"file": ("a.webm", b"x", "audio/webm")})
    assert r.status_code == 503


def test_postgres_bm25_top1(monkeypatch):
    """DATABASE_URL이 있을 때만: Postgres BM25(한국어)로도 문장 3개가 1순위."""
    dsn = _DSN
    if not dsn:
        pytest.skip("DATABASE_URL 없음")
    from core.hybrid import HybridSearch
    from core.models import Embedder, Reranker
    from core.search import load_videos
    monkeypatch.setenv("EMBED_PROVIDER", "off")
    monkeypatch.setenv("RERANK_PROVIDER", "off")
    h = HybridSearch(dsn, Embedder(), Reranker())
    h.build(load_videos(Path(__file__).resolve().parents[1] / "data" / "videos.sample.json"))
    for q, want in [("집밥연구소 김장 영상 틀어줘", "v1"), ("저택의 비밀 21회 찾아 줘", "v4"), ("바다 소리 들려줘", "v3")]:
        assert h.search(q, 5, "bm25", False)[1][0].video_id == want


def test_page_script_served():
    """화면이 부르는 스크립트를 서버가 내준다."""
    assert 'src="index.js"' in client.get("/").text
    assert "javascript" in client.get("/index.js").headers["content-type"]
