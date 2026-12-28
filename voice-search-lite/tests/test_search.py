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


def test_agent_endpoint(monkeypatch):
    """규칙은 LLM 없이 처리하고, 대화마다 따로 기억하고, LLM이 실패해도 서버가 답한다."""
    import agent_bench

    def no_llm(self, messages):
        raise SystemExit("설정 없음")
    monkeypatch.setattr(agent_bench.LLM, "__call__", no_llm)

    def say(text, session="session-a"):
        r = client.post("/api/agent", json={"text": text, "session": session})
        assert r.status_code == 200
        return r.json()
    first = say("저택의 비밀 21회 틀어줘")
    assert first["playing"]["video_id"] == "v4" and first["llm_ms"] == [] and first["first_action_ms"] is not None
    assert say("십 초 뒤로")["calls"] == [["control_player", {"action": "seek", "value": -10}]]
    assert say("십 초 뒤로", "session-b")["calls"] == []  # 다른 대화는 재생 중인 영상이 없다
    assert [h["video_id"] for h in say("모닥불 타는 소리 틀어줘")["results"]][0] == "v27"
    failed = say("기분이 꿀꿀한데 뭐 없을까")
    assert "설정 없음" in failed["error"] and failed["answer"] and failed["playing"]["video_id"] == "v27"
    assert client.post("/api/agent", json={"text": "", "session": "session-a"}).status_code == 422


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
    import psycopg
    with psycopg.connect(dsn, autocommit=True) as c:  # 색인을 새로 만들므로 시제품 서버의 DB와 나눈다
        c.execute("DROP DATABASE IF EXISTS voice_search_pytest WITH (FORCE)")
        c.execute("CREATE DATABASE voice_search_pytest")
    h = HybridSearch(psycopg.conninfo.make_conninfo(dsn, dbname="voice_search_pytest"), Embedder(), Reranker())
    h.build(load_videos(Path(__file__).resolve().parents[1] / "data" / "videos.sample.json"))
    for q, want in [("집밥연구소 김장 영상 틀어줘", "v1"), ("저택의 비밀 21회 찾아 줘", "v4"), ("바다 소리 들려줘", "v3")]:
        assert h.search(q, 5, "bm25", False)[1][0].video_id == want
    # 서버는 색인을 만들지 않고 상태만 본다 (해결방안 P8)
    assert h.status(h.videos) == "ok"
    assert h.status(h.videos[:-1]) == "stale"
    # 연결 풀: 검색을 여러 번 해도 연결은 새로 늘지 않는다 (해결방안 P5)
    assert h._pool_open == 1


def test_reindex_reaches_running_server(monkeypatch):
    """DATABASE_URL이 있을 때만: 비공개로 바뀐 영상은 다시 색인하면 켜 둔 서버의 벡터 검색에서도 빠진다."""
    if not _DSN:
        pytest.skip("DATABASE_URL 없음")
    import time
    import psycopg
    from core.hybrid import HybridSearch

    class FakeEmbedder:
        name, enabled = "fake", True

        def ask(self, q):
            return None

        def embed(self, texts, kind):
            return [[1.0, "김장" in t, "바다" in t] for t in texts]
    with psycopg.connect(_DSN, autocommit=True) as c:
        c.execute("DROP DATABASE IF EXISTS voice_search_pytest WITH (FORCE)")
        c.execute("CREATE DATABASE voice_search_pytest")
    dsn = psycopg.conninfo.make_conninfo(_DSN, dbname="voice_search_pytest")
    monkeypatch.setenv("SEARCH_MIN_SIM", "0.9")
    server, builder = (HybridSearch(dsn, FakeEmbedder(), None) for _ in range(2))
    videos = [{"video_id": "a", "title": "김장"}, {"video_id": "b", "title": "바다"}]
    found = lambda: [h.video_id for h in server.search("김장", 5, "vector", False)[1]]  # noqa: E731
    builder.build(videos)
    assert found() == ["a"]
    server.min_sim = 1.01  # 유사도 1.0도 기준선 아래지만, 말한 낱말이 영상 정보에 그대로 있으면 남긴다
    assert found() == ["a"] and server.search("김장 말고 다른 낱말", 5, "vector", False)[1] == []
    server.min_sim = 0.9
    builder.build(videos[1:])
    server._checked = 0  # 1초가 지난 셈 친다
    until = time.monotonic() + 5
    while found() and time.monotonic() < until:
        time.sleep(0.02)
    assert found() == []


def test_questions_computed_together_are_not_mixed():
    """묶어 계산해도 답은 제 질문으로 가고, 한 묶음이 실패해도 다음 질문은 계산된다."""
    import threading
    from core.models import _Together
    busy, go, sizes = threading.Event(), threading.Event(), []

    def compute(batch):
        busy.set()
        go.wait(5)
        sizes.append(sum(map(len, batch)))
        if [-1] in batch:
            raise ValueError("계산 실패")
        return [sum(ids) for ids in batch]
    ask = _Together(compute, tokens=10)
    answers = [ask([7])]
    assert busy.wait(5)
    answers += [ask([i] * 3) for i in range(20)]
    go.set()
    assert [a.result(5) for a in answers] == [7, *(3 * i for i in range(20))]
    assert sizes == [1, 12, 12, 12, 12, 12]  # 첫 질문을 계산하는 동안 쌓인 것을 묶되, 토큰 10개를 넘기면 그만 모은다
    with pytest.raises(ValueError):
        ask([-1]).result(5)
    assert ask([1, 2]).result(5) == 3


def test_defaults_are_vector_without_rerank():
    from app import SearchRequest
    req = SearchRequest(q="요리")
    assert req.mode == "vector" and req.rerank is False


def test_busy_returns_503_fast(monkeypatch):
    import asyncio
    import time
    import app as app_mod
    monkeypatch.setattr(app_mod, "_slots", asyncio.Semaphore(0))  # 자리가 하나도 없는 상태(몰림)
    monkeypatch.setattr(app_mod, "SEARCH_QUEUE_TIMEOUT", 0.2)
    t0 = time.perf_counter()
    r = client.post("/api/search", json={"q": "요리"})
    assert r.status_code == 503 and "잠시 후" in r.json()["detail"]
    assert time.perf_counter() - t0 < 1
    monkeypatch.setattr(app_mod, "_slots", asyncio.Semaphore(1))
    assert client.post("/api/search", json={"q": "요리"}).status_code == 200


def test_stt_runs_off_the_event_loop(monkeypatch):
    import app as app_mod
    seen = {}

    def fake_transcribe(audio, name, ctype):
        import asyncio
        try:  # 이벤트 루프 안에서 불렸다면 실행 중인 루프가 있다
            asyncio.get_running_loop()
            seen["on_loop"] = True
        except RuntimeError:
            seen["on_loop"] = False
        return "볼륨 올려", "fake", 1.0
    monkeypatch.setattr(app_mod, "transcribe", fake_transcribe)
    r = client.post("/api/stt", files={"file": ("a.webm", b"x" * 10, "audio/webm")})
    assert r.status_code == 200 and r.json()["text"] == "볼륨 올려"
    assert seen["on_loop"] is False  # 스레드에서 돌았다 = 다른 요청을 막지 않는다


def test_reranker_loads_only_when_used(monkeypatch):
    """리랭커를 안 쓰면 모델을 불러오지 않는다 (해결방안 P7)."""
    from core import models
    monkeypatch.setenv("RERANK_PROVIDER", "local")
    monkeypatch.setattr(models, "_local_import", lambda what: (_ for _ in ()).throw(AssertionError("불러옴")))
    models.Reranker()  # 만들기만 해서는 불러오지 않는다


def test_query_embedding_is_cached(monkeypatch):
    """같은 질문은 임베딩을 다시 계산하지 않는다 (해결방안 P4)."""
    from core.hybrid import HybridSearch
    calls = []

    class FakeEmbedder:
        name, enabled = "fake", True

        def ask(self, q):
            return None

        def embed(self, texts, kind):
            calls.append(texts)
            return [[0.1, 0.2]]
    h = HybridSearch("postgresql://unused", FakeEmbedder(), None)
    assert h.query_vec("요리").result() is h.query_vec("요리").result()
    assert len(calls) == 1


def test_e5_direct_same_vectors(monkeypatch):
    """바로 계산한 e5 벡터 = sentence-transformers 벡터. 모델을 받아 둔 컴퓨터에서만 돈다(내려받지 않음)."""
    import pytest
    from huggingface_hub import try_to_load_from_cache
    name = "intfloat/multilingual-e5-small"
    if not isinstance(try_to_load_from_cache(name, "model.safetensors"), str):
        pytest.skip("e5-small 모델이 없음")
    st = pytest.importorskip("sentence_transformers")
    from core.models import Embedder
    monkeypatch.setenv("EMBED_PROVIDER", "local")
    monkeypatch.setenv("EMBED_MODEL", name)
    monkeypatch.setenv("EMBED_DIM", "")
    monkeypatch.setenv("EMBED_DTYPE", "")
    monkeypatch.setenv("MODEL_DEVICE", "cpu")
    texts = ["김장", "끝에 빈칸이 있는 글 ", "긴 글 " * 400] + [f"영상 {i}회" * (i % 7 + 1) for i in range(40)]
    want = st.SentenceTransformer(name, device="cpu").encode([f"passage: {t}" for t in texts], normalize_embeddings=True)
    emb = Embedder()
    one_by_one = [emb.embed([t])[0] for t in texts]  # 글 1개는 numpy, 여러 개는 torch
    for got in (one_by_one, emb.embed(texts)):
        assert max(abs(a - b) for x, y in zip(want.tolist(), got) for a, b in zip(x, y)) < 1e-5


def test_page_and_server_share_mic_code():
    """화면이 부르는 듣기 코드를 서버가 내준다(음성 인식 샘플과 같은 파일)."""
    assert 'src="index.js"' in client.get("/").text
    page = client.get("/index.js")
    assert "javascript" in page.headers["content-type"] and "from '../stt-lite/listen.js'" in page.text
    assert "function listen(" in client.get("/stt-lite/listen.js").text
