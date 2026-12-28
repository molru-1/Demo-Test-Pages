"""음성 검색 테스트 서버.

메인 저장소에 넣을 때는 `router`만 가져가 메인 FastAPI 앱에 붙인다:
    from voice_search.app import router
    app.include_router(router)
테스트 화면(/)과 샘플 데이터 읽기는 이 파일의 아래쪽(테스트 전용)에만 있다.
"""
from __future__ import annotations

import asyncio
import os
import threading
import time
from pathlib import Path
from typing import Literal

import httpx
from dotenv import load_dotenv

from fastapi import APIRouter, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

import agent_bench as bench
from agent import Agent
from core.search import SearchIndex, from_i1, load_videos, timed_search
from core.stt import STTUnavailable, engine_name, transcribe

HERE = Path(__file__).parent
load_dotenv(HERE / ".env")  # 모델·키·DB 주소는 .env에서 (git에 올리지 않음)
MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 짧은 음성 질문만 받는다
# 과부하 보호: 한 프로세스에서 동시에 처리하는 검색 수와, 자리를 기다리는 최대 시간(넘으면 503으로 빨리 알림)
SEARCH_MAX_CONCURRENT = int(os.getenv("SEARCH_MAX_CONCURRENT") or 3)
SEARCH_QUEUE_TIMEOUT = float(os.getenv("SEARCH_QUEUE_TIMEOUT") or 1.5)
BUSY_MESSAGE = "검색이 몰리고 있어요. 잠시 후 다시 말해 주세요."
# 이벤트 루프에서 기다리게 해야 작업 스레드(기본 40개)가 다 찬 뒤의 줄까지 시간 제한이 걸린다
_slots = asyncio.Semaphore(SEARCH_MAX_CONCURRENT)
_quick_slots = asyncio.Semaphore(64)  # 벡터 검색: 스레드·DB 연결을 안 쓰고, 많이 모일수록 묶어 계산해 빨라진다


# ---------- API 규격 (메인과 맞출 부분) ----------
class SearchRequest(BaseModel):
    q: str = Field(..., min_length=1, max_length=200, description="인식된 문장 또는 입력한 검색어")
    k: int = Field(5, ge=1, le=20)
    # 기본은 벡터만: 측정에서 가장 정확하고(1만 개 97%) 가장 쌌다. 하이브리드·리랭커는 비교용 (해결방안 P2·P6)
    mode: Literal["bm25", "vector", "hybrid"] = Field("vector", description="DB 검색일 때 단계 고르기(비교용)")
    rerank: bool = Field(False, description="리랭커가 켜져 있으면 사용(동시 요청에 약해 기본 꺼짐)")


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
    videos = from_i1(videos)  # 메인에서 DB 목록을 바로 넘겨도 공개 전 영상이 섞이지 않게
    dsn = os.getenv("DATABASE_URL", "").strip()
    if not dsn:
        _index = SearchIndex(videos)
        return "memory"
    from core.hybrid import HybridSearch
    from core.models import get_embedder, get_reranker
    _index = HybridSearch(dsn, get_embedder(), get_reranker())
    # 색인은 `python build_index.py`로 따로 만든다. 서버는 상태만 본다: 빨리 켜지고, 여러 프로세스가 표를 동시에 지우지 않는다 (해결방안 P8)
    state = _index.status(videos)
    if state != "ok" and os.getenv("INDEX_ON_START") == "1":  # 혼자 개발할 때만: 켜면서 색인
        return _index.build(videos)
    if state == "missing":
        _index = None  # 검색은 503 "색인이 아직 없어요"
    if state != "ok":
        print(f"[voice-search] 색인 상태: {state}. `python build_index.py`로 만드세요", flush=True)
    return state


@router.get("/health")
def health():
    h = {"ok": True, "index": _index_state, "videos": len(_index.videos) if _index else 0, "stt_engine": engine_name() or None,
         "backend": "memory" if isinstance(_index, SearchIndex) else "postgres"}
    if not isinstance(_index, SearchIndex) and _index is not None:
        h |= {"embed": _index.embedder.name, "rerank": _index.reranker.name}
    return h


@router.post("/search", response_model=SearchResponse)
async def search(req: SearchRequest):
    if _index is None:
        raise HTTPException(503, "검색 색인이 아직 없어요")
    quick = req.mode == "vector" and not req.rerank and getattr(_index, "quick", False)
    slots = _quick_slots if quick else _slots
    try:  # 몰릴 때 수십 초 기다리게 두지 않는다 (해결방안 P3)
        await asyncio.wait_for(slots.acquire(), SEARCH_QUEUE_TIMEOUT)
    except TimeoutError:
        raise HTTPException(503, BUSY_MESSAGE, headers={"Retry-After": "2"})
    try:
        if quick:
            return await _search(req)
        return await run_in_threadpool(lambda: asyncio.run(_search(req)))  # DB·리랭커는 시간이 걸려 스레드에서
    finally:
        slots.release()


async def _search(req: SearchRequest) -> SearchResponse:
    if isinstance(_index, SearchIndex):
        tokens, hits, ms = timed_search(_index, req.q, req.k)
        return SearchResponse(query=req.q, tokens=tokens, took_ms=ms, results=[SearchResult(**h.__dict__) for h in hits])
    t0 = time.perf_counter()
    try:
        tokens, hits, info = await _index.asearch(req.q, req.k, req.mode, req.rerank)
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
        # 오래 걸리는 STT를 이벤트 루프에서 바로 돌리면 그동안 다른 요청이 모두 멈춘다 (해결방안 P1)
        text, engine, ms = await run_in_threadpool(transcribe, audio, file.filename or "speech.webm", file.content_type)
    except STTUnavailable as e:
        raise HTTPException(503, str(e))
    except Exception as e:  # 외부 STT 오류는 내용만 전달하고 서버는 계속 돈다
        raise HTTPException(502, f"STT 처리 실패: {type(e).__name__}: {e}")
    return STTResponse(text=text, engine=engine, took_ms=ms)


# ---------- 테스트 전용 (메인에는 가져가지 않음) ----------
app = FastAPI(title="음성 검색 테스트")
app.include_router(router)
_index_state = set_index(load_videos(os.getenv("VIDEOS_JSON", HERE / "data" / "videos.sample.json")))


class AgentRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=300, description="인식된 문장")
    session: str = Field(..., min_length=8, max_length=64, description="화면이 만든 대화 번호. 같은 번호면 앞 말을 기억한다")


class DemoTools(bench.VirtualTools):
    """가짜 데이터(재생·구독·후원·시청 기록), 팀원 API 결과물 받으면 교체. 영상 검색만 이 서버의 실제 검색을 쓴다."""
    hits: list[dict] | None = None

    def do_search_videos(self, query):
        if _index is None:
            return {"error": "검색 색인이 아직 없어요"}
        try:
            self.hits = [h.model_dump() for h in asyncio.run(_search(SearchRequest(q=query))).results]
        except HTTPException as e:
            return {"error": e.detail}
        return {"results": [{k: h[k] for k in ("video_id", "title", "channel")} for h in self.hits]}


_agents: dict[str, Agent] = {}
# shortcut: 테스트 화면 1개용이라 한 번에 한 마디씩 처리한다, 여러 명이 쓰면 대화마다 잠근다
_agent_lock = threading.Lock()


@app.post("/api/agent")
def agent_say(req: AgentRequest):
    """최신 구현: 규칙(agent_rules.json) 먼저, 규칙에 없는 말만 LLM. LLM을 쓰면 요금이 나온다."""
    with _agent_lock:
        ag = _agents.pop(req.session, None) or Agent(DemoTools(), system=bench.SYSTEM)
        _agents[req.session] = ag
        if len(_agents) > 50:  # 오래 안 쓴 대화부터 지운다
            del _agents[next(iter(_agents))]
        tools, ag.llm = ag.tools, bench.LLM()
        tools.hits, tools.first_action, done, error = None, None, len(tools.calls), None
        t0 = time.perf_counter()
        try:
            answer = ag.say(req.text)
        except (RuntimeError, httpx.HTTPError, SystemExit) as e:  # SystemExit: LLM 설정이 .env에 없음
            error = f"{type(e).__name__}: {e}"
            answer = "요청이 몰려 답하지 못했어요. 1분 뒤에 다시 말해 주세요." if "HTTP 429" in error else "AI가 답하지 못했어요. 다시 말해 주세요."
        finally:
            ag.llm.client.close()
        ms = lambda t: round(t * 1000, 2)
        return {"answer": answer, "error": error, "took_ms": ms(time.perf_counter() - t0),
                "first_action_ms": ms(tools.first_action - t0) if tools.first_action else None,
                "llm_ms": [ms(t) for t in ag.llm.times], "calls": tools.calls[done:], "results": tools.hits,
                "playing": tools.playing and {"video_id": tools.playing, "title": tools.videos[tools.playing]["title"]}}


@app.get("/", include_in_schema=False)
def index_page():
    return FileResponse(HERE / "index.html")


@app.get("/index.js", include_in_schema=False)
def index_js():
    return FileResponse(HERE / "index.js")


@app.get("/stt-lite/listen.js", include_in_schema=False)
def listen_js():
    return FileResponse(HERE.parent / "stt-lite" / "listen.js")
