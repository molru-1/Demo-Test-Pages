from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel

from src.config import settings
from src.db import connect
from src.errors import ApiError
from src.modules.search.index import index
from src.modules.videos.router import SELECT, Video

router = APIRouter(tags=["search"])
if settings.database_url:
    index.keep_fresh()  # 첫 검색이 기다리지 않게 서버가 켜질 때 준비해요


class Found(Video):
    score: float


class SearchResult(BaseModel):
    items: list[Found]
    next_page: None = None  # 검색은 쪽을 나누지 않아요. 목록 모양(I9)만 맞춰요


@router.get("/search")
def search(
    q: Annotated[
        str, Query(min_length=1, max_length=200, pattern=r"^[^\x00]*[^\x00\s][^\x00]*$")
    ],
) -> SearchResult:
    """말한 문장과 뜻이 가까운 영상. 모양은 docs/interfaces/search.md(I6)를 따라요."""
    found = index.search(q)
    if found is None:
        raise ApiError(503, "service_unavailable", "검색을 준비하고 있습니다.")
    if not found:
        return SearchResult(items=[])
    scores = dict(found)
    with connect() as conn:
        rows = conn.execute(f"{SELECT} AND v.video_id = ANY(%s)", [list(scores)])
        items = [row | {"score": round(scores[row["video_id"]], 4)} for row in rows]
    items.sort(key=lambda item: -item["score"])
    return SearchResult(items=items)
