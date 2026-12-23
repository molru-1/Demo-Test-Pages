"""I1 영상 메타데이터 형식(video-metadata.md 초안)을 그대로 읽는지 확인. 값은 문서의 예시에서 가져왔다."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.search import SearchIndex, find_episode, from_i1, load_videos  # noqa: E402

COOK = {"video_id": "v_8f3k2m", "origin": "upload", "title": "요리 초보도 30분이면 끝나는 저녁 3가지",
        "description": "재료 손질부터 마무리까지", "channel": {"id": 1, "handle": "@집밥연구소", "name": "집밥연구소"},
        "category": "기타", "tags": ["집밥", "초보"], "series_title": None, "episode": None, "status": "published"}
FILM = {"video_id": "1rP5pkH9Xdo", "origin": "collected", "title": "피아골(1955) 복원본", "description": "2016년도에 복원한 영화입니다.",
        "channel": {"id": 2, "handle": "@koreanfilm", "name": "한국고전영화"},
        "category": "드라마", "tags": ["이강천", "노경희"], "series_title": None, "episode": None, "status": "published"}


def test_i1_file_is_searchable(tmp_path):
    f = tmp_path / "videos.json"
    f.write_text(json.dumps([COOK, FILM], ensure_ascii=False), encoding="utf-8")
    sample = load_videos(Path(__file__).resolve().parents[1] / "data" / "videos.sample.json")
    idx = SearchIndex(load_videos(f) + sample)  # 영상이 2개뿐이면 BM25 점수가 0이라 샘플과 섞는다
    for q, want in [("초보 저녁 집밥", "v_8f3k2m"), ("노경희 나오는 영화", "1rP5pkH9Xdo")]:
        hit = idx.search(q, 1)[1][0]
        assert hit.video_id == want and isinstance(hit.channel, str)


@pytest.mark.parametrize("status", ["uploading", "processing", "review", "failed"])
def test_only_published_is_searchable(status):
    assert [v["video_id"] for v in from_i1([{**COOK, "status": status}, FILM])] == ["1rP5pkH9Xdo"]


def test_missing_status_is_an_error():
    with pytest.raises(KeyError):
        from_i1([{k: v for k, v in COOK.items() if k != "status"}])


def test_no_published_videos_returns_nothing():
    assert SearchIndex(from_i1([{**COOK, "status": "review"}])).search("요리")[1] == []


def test_category_is_searchable_in_db_text():
    from core.hybrid import HybridSearch, _doc_text
    v = from_i1([FILM])[0]
    assert v["tags"] == ["이강천", "노경희", "드라마"]
    assert "한국고전영화" in _doc_text(v) and "드라마" in _doc_text(v)
    with pytest.raises(ValueError, match="공개 영상"):  # 표를 지우기 전에 멈춘다
        HybridSearch("postgresql://unused", None, None).build([])


def test_converting_twice_changes_nothing():
    assert from_i1(from_i1([COOK, FILM])) == from_i1([COOK, FILM])


EPISODES = [{**FILM, "video_id": f"{name[0]}{n}", "title": f"{n}번째 밤", "series_title": name, "episode": n}
            for name, n in [("저택의 비밀", 20), ("저택의 비밀", 21), ("저택의 비밀", 22), ("왕의 정원", 10), ("왕의 정원", 11)]]


@pytest.mark.parametrize("q, want", [
    ("저택의 비밀 21회 찾아 줘", ["저21"]), ("저택의 비밀 이십일 회", ["저21"]), ("저택의 비밀 스물한 번째 이야기", ["저21"]),
    ("저택에 비밀 21 회", ["저21"]), ("왕의정원 십일회", ["왕11"]), ("드라마 저택의 비밀 22화 틀어줘", ["저22"]),
    ("저택의 비밀 마지막 회 틀어줘", ["저22"]), ("저택의 비밀 99회 틀어줘", []), ("저태계 비밀 21회 틀어줘", ["저21"]),
])
def test_episode_uses_i1_fields(q, want):
    """제목에 작품 이름과 회차가 없어도 series_title·episode로 찾고, 없는 회차는 다른 회차로 대신하지 않는다."""
    assert [h.video_id for h in SearchIndex(from_i1([COOK, FILM, *EPISODES])).search(q)[1]] == want


def test_unknown_series_does_not_return_other_series():
    videos = from_i1([COOK, FILM, *EPISODES])
    for q in ("대장금 21회 틀어줘", "왕의 정치 10회 틀어줘"):  # '왕의 정원'과 네 글자 중 세 글자가 같아도 다른 작품이다
        assert find_episode(videos, q) == (None, {v["video_id"] for v in EPISODES})


@pytest.mark.parametrize("q", ["영화 한 편 추천해 줘", "저택의 비밀 틀어줘", "21회 틀어줘", "요리 영상", "볼륨 올려"])
def test_no_episode_no_filter(q):
    assert find_episode(from_i1(EPISODES), q) == (None, set())
