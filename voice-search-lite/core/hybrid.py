"""Postgres 하이브리드 검색: BM25(pg_search, 한국어 Lindera ko-dic) + 벡터 → RRF → 리랭커.

Elasticsearch의 nori와 같은 사전(mecab-ko-dic 계열 ko-dic)을 Postgres 안에서 쓴다.
질문은 먼저 kiwi로 조사·어미·명령 말("틀어줘")을 걸러서 BM25에 넣는다.
벡터는 DB에 저장하고, 검색할 때는 서버 메모리에 올려 둔 것과 비교한다: 영상 1,500개에 2.3MB, 질문 1개에 0.03ms(DB에 물으면 1.1ms).
"""
from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import os
import queue
import threading
import time
from concurrent.futures import Future
from functools import lru_cache

import numpy as np
import psycopg

from .models import Embedder, Reranker
from .search import SearchHit, find_episode, tokenize

EMBED_CHARS = 512   # 임베딩에 넣는 글자 수(긴 설명은 자름)
RRF_K = 60          # RRF 상수(보통 60)
CANDIDATES = 20     # 각 단계에서 뽑는 후보 수
_BOOST = {"title": 3, "channel": 2, "tags": 2, "description": 1}


def _vec(v: list[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"


def _doc_text(v: dict) -> str:
    tags = v.get("tags") or []
    return " ".join([v.get("title", ""), v.get("channel", ""), " ".join(tags) if isinstance(tags, list) else str(tags), v.get("description", "")])


class HybridSearch:
    def __init__(self, dsn: str, embedder: Embedder, reranker: Reranker, cache_dir: str | None = None):
        self.dsn, self.embedder, self.reranker = dsn, embedder, reranker
        self.cache_dir = cache_dir  # 시험용: 임베딩을 파일로 남겨 다시 색인할 때 재사용
        self.videos: list[dict] = []
        # 질문과 영상의 벡터 유사도(코사인)가 이보다 낮으면 결과에서 뺀다. 모델마다 값이 달라 시험지로 정한다(eval.py --sims). 비우면 끔
        self.min_sim = float(os.getenv("SEARCH_MIN_SIM") or 0) or None
        # DB 연결을 다시 쓴다(검색마다 새로 열지 않음). 프로세스 수 × DB_POOL_MAX가 DB 한도를 넘지 않게 정한다 (해결방안 P5)
        self._pool: queue.LifoQueue = queue.LifoQueue()
        self._pool_max = int(os.getenv("DB_POOL_MAX") or 8)
        self._pool_open = 0
        self._pool_lock = threading.Lock()
        # 같은 질문이 다시 오면 질문 임베딩을 다시 계산하지 않는다(QUERY_CACHE=0이면 끔) (해결방안 P4)
        self._asked = lru_cache(maxsize=int(os.getenv("QUERY_CACHE") or 1000))(self._ask)
        self._loaded = None  # (색인 표시 sig, {video_id: 줄 번호}, [(video_id, 제목, 채널, 문서)], 벡터)
        self._checked = 0.0
        self._load_lock = threading.Lock()

    def _ask(self, q: str) -> Future:
        answer = self.embedder.ask(q)
        if answer is None:  # 묶어 계산하지 않는 모델은 여기서 계산을 끝낸다
            v = np.array(self.embedder.embed([q], "query")[0], dtype=np.float32)
            answer = Future()
            answer.set_result(v / np.linalg.norm(v))
        return answer

    def query_vec(self, q: str) -> Future:
        answer = self._asked(q)
        if answer.done() and answer.exception():  # 실패한 답은 다시 쓰지 않는다
            self._asked.cache_clear()
            answer = self._asked(q)
        return answer

    @property
    def quick(self) -> bool:
        """벡터 검색에서 기다릴 일이 모델 계산뿐인지. 그러면 스레드 없이 asearch를 바로 불러도 된다."""
        return self.embedder.together is not None and self._loaded is not None

    def _videos(self):
        """메모리에 올려 둔 영상 정보와 벡터. 1초에 한 번 뒤에서 DB를 보고, build_index.py로 색인이 바뀌었으면 다시 읽는다."""
        # shortcut: 영상 전체와 비교한다, 10만 개(150MB)를 넘기면 pgvector HNSW로
        if self._loaded is None:
            with self._load_lock:
                if self._loaded is None:
                    self._load()
        elif time.monotonic() - self._checked > 1 and self._load_lock.acquire(blocking=False):
            threading.Thread(target=self._refresh, daemon=True).start()
        return self._loaded

    def _refresh(self):
        try:
            self._load()  # DB가 끊겼으면 오류만 남고, 올려 둔 것으로 계속 찾는다
        finally:
            self._load_lock.release()

    def _load(self):
        self._checked = time.monotonic()
        with self._conn() as c:
            row = c.execute("SELECT v FROM vs_meta WHERE k='sig'").fetchone()
            if self._loaded and (not row or row[0] == self._loaded[0]):
                return
            emb = "emb" if self.embedder.enabled else "NULL"
            rows = c.cursor(binary=True).execute(f"SELECT video_id, title, channel, doc, {emb} FROM vs_videos ORDER BY id").fetchall()
        vecs = None
        if self.embedder.enabled:  # pgvector의 이진 형식: 차원 수 2바이트, 빈 2바이트, 그다음 4바이트 실수들
            vecs = np.array([np.frombuffer(r[4], ">f4", offset=4) for r in rows], dtype=np.float32)
            vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
        self._loaded = row and row[0], {r[0]: i for i, r in enumerate(rows)}, [r[:4] for r in rows], vecs

    @contextlib.contextmanager
    def _conn(self):
        """풀에서 연결을 빌려 쓰고 돌려준다. 다 빌려 갔으면 하나가 돌아올 때까지(최대 10초) 기다린다."""
        try:
            c = self._pool.get_nowait()
        except queue.Empty:
            with self._pool_lock:
                new = self._pool_open < self._pool_max
                self._pool_open += new
            if not new:
                c = self._pool.get(timeout=10)
            else:
                try:
                    c = psycopg.connect(self.dsn, autocommit=True)
                except Exception:
                    with self._pool_lock:
                        self._pool_open -= 1
                    raise
        if c.closed or c.broken:  # DB가 다시 켜졌거나 연결이 끊긴 경우
            c = psycopg.connect(self.dsn, autocommit=True)
        try:
            yield c
        except Exception:
            if c.broken:
                c.close()
            raise
        finally:
            if c.closed:
                with self._pool_lock:
                    self._pool_open -= 1
            else:
                self._pool.put(c)

    def signature(self, videos: list[dict]) -> str:
        return hashlib.sha256((json.dumps(videos, ensure_ascii=False, sort_keys=True) + self.embedder.name).encode()).hexdigest()

    def status(self, videos: list[dict]) -> str:
        """색인을 만들지 않고 상태만 본다: ok(영상 목록과 같음) | stale(다름) | missing(없음)."""
        self.videos = videos
        with self._conn() as c:
            has = c.execute("SELECT to_regclass('vs_meta') IS NOT NULL AND to_regclass('vs_videos') IS NOT NULL").fetchone()[0]
            if not has:
                return "missing"
            row = c.execute("SELECT v FROM vs_meta WHERE k='sig'").fetchone()
        return "ok" if row and row[0] == self.signature(videos) else "stale"

    def build(self, videos: list[dict]) -> str:
        """영상 목록이나 임베딩 모델이 바뀌었을 때만 다시 색인한다(API 임베딩 비용을 아끼려고)."""
        if not videos:
            raise ValueError("색인할 공개 영상이 없어요")
        self.videos = videos
        sig = self.signature(videos)
        with self._conn() as c:
            c.execute("CREATE EXTENSION IF NOT EXISTS pg_search")
            c.execute("CREATE EXTENSION IF NOT EXISTS vector")
            c.execute("CREATE TABLE IF NOT EXISTS vs_meta (k text PRIMARY KEY, v text)")
            row = c.execute("SELECT v FROM vs_meta WHERE k='sig'").fetchone()
            if row and row[0] == sig:
                return "kept"
            dim = None
            embs: list[list[float]] = []
            if self.embedder.enabled:
                docs = [_doc_text(v)[:EMBED_CHARS] for v in videos]
                cache = None
                if self.cache_dir:
                    from pathlib import Path
                    key = hashlib.sha256(("\n".join(docs) + self.embedder.name).encode()).hexdigest()[:16]
                    cache = Path(self.cache_dir) / f"emb_{key}.json"
                    if cache.exists():
                        embs = json.loads(cache.read_text())
                t0 = time.perf_counter()
                for i in range(len(embs), len(docs), 256):  # 많을 때 진행 상황을 보여 준다
                    embs += self.embedder.embed(docs[i:i + 256], "passage")
                    if len(docs) > 2000 and (i // 256) % 20 == 0:
                        print(f"  임베딩 {len(embs)}/{len(docs)} ({time.perf_counter() - t0:.0f}s)", flush=True)
                        if cache:  # 오래 걸리는 모델은 중간에 끊겨도 이어서 하도록 중간 저장
                            cache.parent.mkdir(parents=True, exist_ok=True)
                            cache.write_text(json.dumps([[round(x, 5) for x in e] for e in embs]))
                if cache:
                    cache.parent.mkdir(parents=True, exist_ok=True)
                    cache.write_text(json.dumps([[round(x, 5) for x in e] for e in embs]))
                dim = len(embs[0])
            c.execute("DROP TABLE IF EXISTS vs_videos")
            c.execute(f"""CREATE TABLE vs_videos (
                id serial PRIMARY KEY, video_id text UNIQUE NOT NULL,
                title text, channel text, description text, tags text, doc text
                {f', emb vector({dim})' if dim else ''})""")
            cols_in = "video_id,title,channel,description,tags,doc" + (",emb" if dim else "")
            with c.cursor().copy(f"COPY vs_videos ({cols_in}) FROM STDIN") as cp:  # 한 줄씩 INSERT보다 훨씬 빠름
                for i, v in enumerate(videos):
                    tags = v.get("tags") or []
                    row = [v["video_id"], v.get("title", ""), v.get("channel", ""), v.get("description", ""),
                           " ".join(tags) if isinstance(tags, list) else str(tags), _doc_text(v)]
                    cp.write_row(row + ([_vec(embs[i])] if dim else []))
            c.execute("SET maintenance_work_mem = '512MB'")  # BM25 색인을 메모리 안에서 만들도록
            cols = ", ".join(f"({f}::pdb.lindera(korean))" for f in _BOOST)
            c.execute(f"CREATE INDEX vs_bm25 ON vs_videos USING paradedb (id, {cols})")
            c.execute("INSERT INTO vs_meta VALUES ('sig', %s) ON CONFLICT (k) DO UPDATE SET v = EXCLUDED.v", [sig])
        return "rebuilt"

    def _bm25(self, q: str) -> list[str]:
        where = " OR ".join(f"{f} ||| %(q)s::pdb.boost({b})" for f, b in _BOOST.items())
        with self._conn() as c:
            return [r[0] for r in c.execute(f"SELECT video_id FROM vs_videos WHERE {where} ORDER BY pdb.score(id) DESC LIMIT {CANDIDATES}", {"q": q})]

    def search(self, *args) -> tuple[list[str], list[SearchHit], dict]:
        """asearch와 같다. 스레드나 스크립트에서 부른다."""
        return asyncio.run(self.asearch(*args))

    async def asearch(self, q: str, k: int = 5, mode: str = "hybrid", rerank: bool = True) -> tuple[list[str], list[SearchHit], dict]:
        """mode: bm25 | vector | hybrid. 단계별 순위와 시간을 info로 돌려준다.

        질문 벡터만 await로 기다린다. DB(bm25·hybrid)와 리랭커는 그 자리에서 멈춰 기다리므로 서버의 이벤트 루프에서 바로 부르지 않는다.
        """
        t: dict[str, float] = {}
        toks = tokenize(q)
        exact, skip = find_episode(self.videos, q)
        if exact is not None:
            return toks, exact[:k], {"bm25_ms": 0, "vector_ms": 0, "rerank_ms": 0, "mode": "episode", "reranked": False, "min_sim": self.min_sim,
                                     "dropped": 0, "similarity": {}, "bm25_ranks": {}, "vector_ranks": {}}
        _, at, rows, vecs = self._videos()
        t0 = time.perf_counter()
        bm = [at[v] for v in self._bm25(" ".join(toks)) if v in at] if toks and mode in ("bm25", "hybrid") else []
        t["bm25_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        t0 = time.perf_counter()
        sims, vec = None, []
        if self.embedder.enabled and mode in ("vector", "hybrid"):
            sims = vecs @ await asyncio.wrap_future(self.query_vec(q))
            near = np.argpartition(-sims, CANDIDATES)[:CANDIDATES] if len(sims) > CANDIDATES else np.arange(len(sims))
            vec = near[np.argsort(-sims[near])].tolist()
        t["vector_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        fused: dict[int, float] = {}
        for ranks in (bm, vec):
            for r, i in enumerate(ranks):
                fused[i] = fused.get(i, 0.0) + 1.0 / (RRF_K + r + 1)
        order = [i for i in sorted(fused, key=fused.get, reverse=True)[:CANDIDATES] if rows[i][0] not in skip]
        dropped = 0
        if self.min_sim and sims is not None:  # 기준선 아래는 "맞는 영상 없음"으로 보고 뺀다 (BM25만 쓸 때는 유사도가 없어 그대로)
            # 말한 낱말이 절반 넘게 영상 정보에 그대로 있으면 0.02 낮은 것까지 남긴다
            kept = [i for i in order if sims[i] >= self.min_sim
                    or sims[i] >= self.min_sim - 0.02 and 2 * sum(w in rows[i][3].lower() for w in toks) > len(toks)]
            dropped, order = len(order) - len(kept), kept
        # 벡터만 쓸 때는 RRF 대신 실제 유사도를 점수로 보여 준다
        scores = {i: (sims[i] if mode == "vector" else fused[i]) for i in order}
        t0 = time.perf_counter()
        reranked = False
        if rerank and self.reranker.enabled and order:
            rs = self.reranker.scores(q, [rows[i][3] for i in order])
            scores = dict(zip(order, rs))
            order = sorted(order, key=scores.get, reverse=True)
            reranked = True
        t["rerank_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        hits = [SearchHit(n + 1, *rows[i][:3], round(float(scores[i]), 4)) for n, i in enumerate(order[:k])]
        info = {**t, "mode": mode, "reranked": reranked, "min_sim": self.min_sim, "dropped": dropped,
                "similarity": {rows[i][0]: round(float(sims[i]), 4) for i in order[:k]} if sims is not None else {},
                "bm25_ranks": {rows[i][0]: r + 1 for r, i in enumerate(bm)},
                "vector_ranks": {rows[i][0]: r + 1 for r, i in enumerate(vec)}}
        return toks, hits, info
