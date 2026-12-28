"""음성 검색 테스트 서버.

메인 저장소에 넣을 때는 `router`만 가져가 메인 FastAPI 앱에 붙인다:
    from voice_search.app import router
    app.include_router(router)
테스트 화면(/)과 샘플 데이터 읽기는 이 파일의 아래쪽(테스트 전용)에만 있다.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

from fastapi import APIRouter, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from core.search import SearchIndex, load_videos, timed_search
from core.stt import STTUnavailable, engine_name, transcribe

HERE = Path(__file__).parent
load_dotenv(HERE / ".env")  # 모델·키·DB 주소는 .env에서 (git에 올리지 않음)
MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 짧은 음성 질문만 받는다


# ---------- API 규격 (메인과 맞출 부분) ----------
class SearchRequest(BaseModel):
    q: str = Field(..., min_length=1, max_length=200, description="인식된 문장 또는 입력한 검색어")
    k: int = Field(5, ge=1, le=20)
    mode: Literal["bm25", "vector", "hybrid"] = Field("hybrid", description="DB 검색일 때 단계 고르기(비교용)")
    rerank: bool = Field(True, description="리랭커가 켜져 있으면 사용")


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
    backend: str = "memory"
    info: dict | None = Field(None, description="단계별 순위·시간(디버그용, 화면은 쓰지 않아도 됨)")


class IntentRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=300, description="인식된 문장")
    history: list[str] = Field(default_factory=list, max_length=50, description="최근 시청한 영상 제목(LLM이 '저번에 보던 거'를 고를 때)")
    use_llm: bool = Field(True, description="규칙으로 안 될 때 LLM을 부를지(LLM_PROVIDER=api일 때만)")


class STTResponse(BaseModel):
    text: str
    engine: str
    took_ms: float


router = APIRouter(prefix="/api", tags=["voice-search"])
_index = None  # SearchIndex(메모리 BM25) 또는 HybridSearch(Postgres)


def set_index(videos: list[dict]) -> str:
    """DATABASE_URL이 있으면 Postgres 하이브리드, 없으면 메모리 BM25."""
    global _index
    dsn = os.getenv("DATABASE_URL", "").strip()
    if not dsn:
        _index = SearchIndex(videos)
        return "memory"
    from core.hybrid import HybridSearch
    from core.models import get_embedder, get_reranker
    _index = HybridSearch(dsn, get_embedder(), get_reranker())
    return _index.build(videos)


@router.get("/health")
def health():
    h = {"ok": True, "videos": len(_index.videos) if _index else 0, "stt_engine": engine_name() or None,
         "backend": "memory" if isinstance(_index, SearchIndex) else "postgres"}
    if not isinstance(_index, SearchIndex) and _index is not None:
        h |= {"embed": _index.embedder.name, "rerank": _index.reranker.name}
    return h


@router.post("/search", response_model=SearchResponse)
def search(req: SearchRequest):
    if _index is None:
        raise HTTPException(503, "검색 색인이 아직 없어요")
    if isinstance(_index, SearchIndex):
        tokens, hits, ms = timed_search(_index, req.q, req.k)
        return SearchResponse(query=req.q, tokens=tokens, took_ms=ms, results=[SearchResult(**h.__dict__) for h in hits])
    import time
    t0 = time.perf_counter()
    try:
        tokens, hits, info = _index.search(req.q, req.k, req.mode, req.rerank)
    except Exception as e:  # 모델 API·DB 오류는 내용만 전달
        raise HTTPException(502, f"검색 실패: {type(e).__name__}: {e}")
    return SearchResponse(query=req.q, tokens=tokens, took_ms=round((time.perf_counter() - t0) * 1000, 2),
                          results=[SearchResult(**h.__dict__) for h in hits], backend="postgres", info=info)


@router.post("/intent")
def intent(req: IntentRequest):
    """명령인지 검색인지 판단하고 명령을 정리한다. 규칙 먼저, 안 되면(needs_llm) LLM."""
    import time
    from core import llm
    from core.intent import parse
    t0 = time.perf_counter()
    it = parse(req.text)
    llm_error = None
    if it.needs_llm and req.use_llm and llm.enabled():
        try:
            it = llm.classify(req.text, req.history)
        except Exception as e:  # LLM이 실패해도 규칙 결과는 돌려준다
            llm_error = f"{type(e).__name__}: {e}"
    out = it.to_dict()
    out |= {"took_ms": round((time.perf_counter() - t0) * 1000, 2), "llm_enabled": llm.enabled(), "llm_error": llm_error}
    return out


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


@app.get("/index.js", include_in_schema=False)
def index_js():
    return FileResponse(HERE / "index.js")
