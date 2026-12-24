"""검색·음성 API 테스트 (#78). 기준: docs/api/conventions.md (I9 초안, PR 151)

API를 아직 만들지 않았으면 건너뛰고, 주소가 생기면 저절로 돌아요.
"""

import pytest
from fastapi.testclient import TestClient

from src.main import app

SEARCH = "/api/v1/search"
STT = "/api/v1/voice/stt"

client = TestClient(app)
paths = app.openapi()["paths"]
needs_search = pytest.mark.skipif(SEARCH not in paths, reason="검색 API가 아직 없음")
needs_stt = pytest.mark.skipif(STT not in paths, reason="음성 API가 아직 없음")


def assert_error(res, status: int, code: str) -> dict:
    assert res.status_code == status
    error = res.json()["error"]
    assert error["code"] == code
    assert error["message"]
    assert res.headers["cache-control"] == "no-store"
    return error


@needs_search
def test_search_returns_items():
    # 로그인 머리글 없이 보내요. 결과가 0개여도 200이에요.
    res = client.get(SEARCH, params={"q": "바다 다큐멘터리"})
    assert res.status_code == 200
    items = res.json()["items"]
    assert isinstance(items, list)
    assert all(isinstance(item["video_id"], str) for item in items)


@needs_search
def test_search_without_q():
    error = assert_error(client.get(SEARCH), 422, "invalid_request")
    assert [f["field"] for f in error["fields"]] == ["q"]


@needs_search
def test_search_rejects_post():
    assert_error(client.post(SEARCH), 405, "method_not_allowed")


@needs_stt
def test_stt_without_audio():
    assert_error(client.post(STT), 422, "invalid_request")


@needs_stt
def test_stt_unreadable_audio():
    # 파일 이름표 "file"은 시제품을 따랐어요. I6에서 다르게 정하면 바꿔요.
    files = {"file": ("voice.webm", b"not audio", "audio/webm")}
    assert_error(client.post(STT, files=files), 400, "audio_unreadable")


@needs_stt
def test_stt_rejects_get():
    assert_error(client.get(STT), 405, "method_not_allowed")
