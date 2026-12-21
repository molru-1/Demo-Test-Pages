"""음성 검색 테스트 서버.

메인 저장소에 넣을 때는 `router`만 가져가 메인 FastAPI 앱에 붙인다:
    from voice_search.app import router
    app.include_router(router)
테스트 화면(/)과 샘플 데이터 읽기는 이 파일의 아래쪽(테스트 전용)에만 있다.
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from core.search import SearchIndex, load_videos, timed_search
from core.stt import STTUnavailable, engine_name, transcribe

HERE = Path(__file__).parent
MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 짧은 음성 질문만 받는다


# ---------- API 규격 (메인과 맞출 부분) ----------
class SearchRequest(BaseModel):
    q: str = Field(..., min_length=1, max_length=200, description="인식된 문장 또는 입력한 검색어")
    k: int = Field(5, ge=1, le=20)


class SearchResult(BaseModel):
    rank: int
    video_id: str
    title: str
    channel: str
    score: float


class SearchResponse(BaseModel):
    query: str
    tokens: list[str]
    took_ms: float
    results: list[SearchResult]


class STTResponse(BaseModel):
    text: str
    engine: str
    took_ms: float


router = APIRouter(prefix="/api", tags=["voice-search"])
_index: SearchIndex | None = None


def set_index(videos: list[dict]) -> None:
    global _index
    _index = SearchIndex(videos)


@router.get("/health")
def health():
    return {"ok": True, "videos": len(_index.videos) if _index else 0, "stt_engine": engine_name() or None}


@router.post("/search", response_model=SearchResponse)
def search(req: SearchRequest):
    if _index is None:
        raise HTTPException(503, "검색 색인이 아직 없어요")
    tokens, hits, ms = timed_search(_index, req.q, req.k)
    return SearchResponse(query=req.q, tokens=tokens, took_ms=ms, results=[SearchResult(**h.__dict__) for h in hits])


@router.post("/stt", response_model=STTResponse)
async def stt(file: UploadFile = File(...)):
    audio = await file.read()
    if not audio:
        raise HTTPException(400, "음성 파일이 비어 있어요")
    if len(audio) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "음성 파일이 너무 커요 (10MB 이하)")
    try:
        text, engine, ms = transcribe(audio, file.filename or "speech.webm", file.content_type)
    except STTUnavailable as e:
        raise HTTPException(503, str(e))
    except Exception as e:  # 외부 STT 오류는 내용만 전달하고 서버는 계속 돈다
        raise HTTPException(502, f"STT 처리 실패: {type(e).__name__}: {e}")
    return STTResponse(text=text, engine=engine, took_ms=ms)


# ---------- 테스트 전용 (메인에는 가져가지 않음) ----------
app = FastAPI(title="음성 검색 테스트")
app.include_router(router)
set_index(load_videos(os.getenv("VIDEOS_JSON", HERE / "data" / "videos.sample.json")))


@app.get("/", include_in_schema=False)
def index_page():
    return FileResponse(HERE / "index.html")
