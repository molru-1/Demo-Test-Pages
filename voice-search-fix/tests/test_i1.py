"""I1 영상 메타데이터 형식(video-metadata.md 초안)을 그대로 읽는지 확인. 값은 문서의 예시에서 가져왔다."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.search import SearchIndex, from_i1, load_videos  # noqa: E402

COOK = {"video_id": "v_8f3k2m", "origin": "upload", "title": "요리 초보도 30분이면 끝나는 저녁 3가지",
        "description": "재료 손질부터 마무리까지", "channel": {"id": 1, "handle": "@집밥연구소", "name": "집밥연구소"},
        "category": "요리", "tags": ["집밥", "초보"], "status": "published"}
FILM = {"video_id": "1rP5pkH9Xdo", "origin": "collected", "title": "피아골(1955) 복원본", "description": "2016년도에 복원한 영화입니다.",
        "channel": {"id": 2, "handle": "@koreanfilm", "name": "한국고전영화"},
        "category": "드라마", "tags": ["이강천", "노경희"], "status": "published"}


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
