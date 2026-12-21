"""완료 기준: 영상 찾는 문장 3개가 올바른 영상을 1순위로 찾는다 (+ 규격 확인)."""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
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
