c('tools', '도구', '22개 · VirtualTools', {
  s: '규칙과 LLM이 함께 쓰는 실행 기능 22개.',
  d: `[[video-tools]], [[player-tools]], [[social-tools]]로 나뉜다. 어느 쪽이 부르든 [[arg-check|같은 확인]]을 거치고, 후원은 [[confirm-lock|동의]]까지 받는다.

**가짜 데이터:** 테스트 화면에서 영상 검색만 실제 [[search]]를 쓴다. 재생, 구독, 후원, 시청 기록은 정해 둔 값으로 답한다. 팀원 API가 나오면 교체한다.`,
  f: 'app.py:188',
  code: String.raw`class DemoTools(bench.VirtualTools):
    """가짜 데이터(재생·구독·후원·시청 기록), 팀원 API 결과물 받으면 교체. 영상 검색만 이 서버의 실제 검색을 쓴다."""
    hits: list[dict] | None = None

    def do_search_videos(self, query):
        if _index is None:
            return {"error": "검색 색인이 아직 없어요"}
        try:
            self.hits = [h.model_dump() for h in _search(SearchRequest(q=query)).results]
        except HTTPException as e:
            return {"error": e.detail}
        return {"results": [{k: h[k] for k in ("video_id", "title", "channel")} for h in self.hits]}`,
});
c('video-tools', '영상 도구', 'search_videos · play_video', {
  s: '영상을 찾고, 정보를 보고, 튼다.',
  d: `- «search_videos»: [[search|검색]]해서 5개까지 돌려준다
- «get_video»: 설명과 태그
- «get_history»: 최근 본 영상과 멈춘 위치
- «get_live_streams», «get_new_videos»: 라이브와 구독 채널의 새 영상
- «play_video»: 재생. 이어 볼 위치를 줄 수 있다

없는 영상 번호를 받으면 오류를 돌려주고, 보던 영상은 그대로 둔다.`,
  f: 'agent.py:116',
  code: String.raw`def do_play_video(self, video_id: str, start_seconds: int = 0) -> dict:
    title = self.videos[video_id]["title"]  # 없는 영상이면 KeyError. 보던 영상은 그대로 둔다
    self.playing = video_id
    return {"playing": title, "start_seconds": start_seconds}`,
});
c('player-tools', '플레이어 조작', 'control_player', {
  s: '지금 나오는 영상을 멈추고, 넘기고, 소리와 자막을 바꾼다.',
  d: `동작은 11가지다. 재생, 멈춤, 이동, 볼륨, 음소거 켜기와 끄기, 자막 켜기와 끄기, 음성 해설 켜기와 끄기, 배속.

[[command-rules]]이 맡는 말은 대부분 여기로 온다. 재생 중인 영상이 없으면 "지금 재생 중인 영상이 없어요"라고 답한다. 꺼짐 타이머, 읽는 속도, 화면 이동은 다른 도구다.`,
  f: 'agent.py:121',
  code: String.raw`def do_control_player(self, action: str, value: float | None = None) -> dict:
    if action not in ACTIONS:
        raise ValueError(action)
    if action in ("seek", "volume", "speed") and value is None:
        raise ValueError(f"{action}에는 value가 필요해요")
    if not self.playing:
        return {"error": "재생 중인 영상이 없어요"}
    return {"ok": True}`,
});
c('social-tools', '구독 · 댓글 · 후원', 'subscribe · write_comment', {
  s: '구독, 좋아요, 댓글, 채팅, 후원, 나중에 볼 목록을 다룬다.',
  d: `댓글과 채팅은 남에게 보이는 글이다. 규칙은 어디까지가 쓸 말인지 분명할 때만 처리하고, 아니면 [[llm]]에 넘긴다.

후원은 되돌릴 수 없어서 [[confirm-lock]]을 거친다.`,
  f: 'agent_bench.py:107',
  code: String.raw`def do_write_comment(self, text): return self._need_playing()
def do_get_live_streams(self): return {"results": self._brief(["v30", "v31", "v59"])}
def do_send_chat(self, text): return self._need_playing()
def do_donate(self, amount_won): return self._need_playing() | {"donated_won": amount_won}`,
});
c('arg-check', '값 확인', 'Tools.run()', {
  s: '도구 이름과 값을 믿지 않고 실행 전에 확인한다.',
  d: `LLM은 없는 도구 이름이나 틀린 값을 줄 수 있다. 그때 프로그램을 멈추지 않고 오류를 돌려줘 [[tool-loop|다음 차례]]에 고치게 한다.

실제로 성공한 일만 기록에 남긴다. 정답 채점과 화면의 "실행한 일"은 이 기록을 쓴다.`,
  f: 'agent.py:84',
  code: String.raw`def run(self, name: str, args: dict) -> dict:
    """모델이 준 이름과 값은 믿지 않고 확인한다. 틀리면 오류를 돌려줘 모델이 고치게 한다."""
    fn = getattr(self, "do_" + name, None)
    if not fn:
        return {"error": f"없는 도구: {name}"}
    if name in CONFIRM:
        if self.agreed != (name, args):
            self.waiting = (name, args)
            return {"error": "아직 실행하지 않았다. 값을 말하며 정말 할지 사용자에게 물어라. 동의하면 같은 값으로 다시 불러라"}
        self.agreed = None
    try:
        out = fn(**args)
    except (TypeError, KeyError, ValueError) as e:
        return {"error": f"값이 틀렸어요: {e}"}
    except httpx.HTTPError as e:
        return {"error": f"검색 서버 오류: {type(e).__name__}"}
    if "error" not in out:
        self.calls.append((name, args))
    return out`,
});
c('confirm-lock', '후원 동의', 'CONFIRM · hear()', {
  s: '후원은 금액을 묻고, 바로 다음 말로 동의해야 실행한다.',
  d: `"응", "네, 보내 줘"처럼 말 전체가 동의일 때만 통한다. "응 근데 잠깐"은 동의로 보지 않는다. 동의는 물어본 도구와 금액에만, 1번만 통한다.

시험에서 LLM이 확인을 묻지 않고 가짜 후원을 실행한 일이 1번 있었다. 그 뒤 LLM의 판단에 맡기지 않고 코드로 막았다.`,
  f: 'agent.py:73',
  code: String.raw`def hear(self, text: str) -> None:
    """사용자가 말할 때마다 부른다. 동의는 바로 앞에 물어본 것에만, 한 번만 통한다."""
    said = text.strip(" .!")
    self.agreed = self.waiting if said and _YES.fullmatch(said) else None
    self.waiting = None`,
});

c('search', '영상 검색', 'core/hybrid.py', {
  s: '말과 뜻이 가까운 영상을 찾아 순서대로 돌려준다.',
  d: `작품과 [[episode|회차]]를 말했으면 숫자로 바로 찾는다. 아니면 말을 [[embedding|숫자 목록]]으로 바꾸고 [[hnsw]]로 가까운 영상을 찾은 뒤, [[cutoff|기준선]]보다 낮은 것을 뺀다.

기본은 이 벡터 검색이다. [[bm25]], [[rrf]], [[reranker]]는 비교할 때 고르는 단계다. «DATABASE_URL» 이 없으면 DB 없이 메모리의 BM25로 찾는다. 팀에서 쓸 검색 DB는 아직 정하지 않았다.`,
  f: 'core/hybrid.py:170',
  code: String.raw`toks = tokenize(q)
exact, skip = find_episode(self.videos, q)
if exact is not None:
    return toks, exact[:k], {"bm25_ms": 0, "vector_ms": 0, "rerank_ms": 0, "mode": "episode", "reranked": False, "min_sim": self.min_sim,
                             "dropped": 0, "similarity": {}, "bm25_ranks": {}, "vector_ranks": {}}`,
});
c('episode', '회차 찾기', 'find_episode()', {
  s: '"저택의 비밀 이십일 회"를 작품 이름과 21로 나눠 찾는다.',
  d: `뜻을 비교하는 검색은 21회와 22회를 구별하지 못한다. 그래서 회차는 영상 정보의 «series_title» 과 «episode» 를 직접 비교한다.

아는 작품인데 그 회차가 없으면 빈 결과를 낸다. "저택에 비밀"처럼 잘못 인식된 이름도 비슷한 작품으로 맞춘다.`,
  f: 'core/search.py:60',
  code: String.raw`same = ({said} & names or {n for n in names if n in said or said in n}
        or set(difflib.get_close_matches(said, names, 1, 0.7)))  # STT 오류: '저택에 비밀'
if not same:
    return None, {v["video_id"] for _, v in eps}
found = [v for n, v in eps if n in same]
if isinstance(ep, str):  # 마지막·최신
    ep = max(v["episode"] for v in found)
return [SearchHit(i, v["video_id"], v.get("title", ""), v.get("channel", ""), 1.0)
        for i, v in enumerate((v for v in found if v["episode"] == ep), 1)], set()`,
});
c('embedding', '임베딩', 'multilingual-e5-small', {
  s: '글을 뜻이 담긴 숫자 목록으로 바꾼다.',
  d: `뜻이 가까운 글은 숫자 목록도 가깝다. 제목에 없는 말로 찾아도 영상이 나오는 까닭이다. 그래픽카드 없이 CPU로 돌린다.

같은 질문이 다시 오면 계산하지 않도록 질문 1,000개까지 기억한다. 모델은 «.env» 에서 바꾸고, 바꾸면 [[index-build|색인을 다시]] 만들어야 한다.`,
  f: 'core/models.py:102',
  code: String.raw`if "e5" in self.model.lower() and "instruct" not in self.model.lower():
    texts = [f"{kind}: {t}" for t in texts]  # e5 계열은 "query: "/"passage: " 머리말이 필요
out = self._st.encode(texts, normalize_embeddings=True, batch_size=int(_env("EMBED_BATCH", "32")), **extra).tolist()`,
});
c('hnsw', '가까운 영상 찾기', 'pgvector HNSW', {
  s: '질문과 가까운 영상 20개를 모두 비교하지 않고 찾는다.',
  d: `가까운 것끼리 미리 이어 둔 길을 따라간다. 그래서 영상이 많아도 하나하나 비교하지 않는다. 대신 드물게 가장 가까운 것을 놓칠 수 있다.

길은 [[index-build]] 때 [[video-table]]에 만들어 둔다.`,
  f: 'core/hybrid.py:163',
  code: String.raw`def _vector(self, c, qv: str) -> list[int]:
    rows = c.execute(f"SELECT id FROM vs_videos ORDER BY emb <=> %s::vector LIMIT {CANDIDATES}", [qv]).fetchall()
    return [r[0] for r in rows]`,
});
c('cutoff', '기준선', 'SEARCH_MIN_SIM', {
  s: '질문과 너무 먼 영상을 빼서 "없음"이라고 답할 수 있게 한다.',
  d: `벡터 검색은 맞는 영상이 없어도 그나마 가까운 것을 내놓는다. 유사도가 기준선보다 낮으면 결과에서 뺀다.

값은 모델마다 다르다. e5-small은 0.82로 정했다. 가짜 영상 60개로 정한 값이라 실제 영상으로 다시 정해야 한다.`,
  f: 'core/hybrid.py:194',
  code: String.raw`if self.min_sim and sims:  # 기준선 아래는 "맞는 영상 없음"으로 보고 뺀다 (BM25만 쓸 때는 유사도가 없어 그대로)
    kept = [i for i in order if sims.get(i, 0) >= self.min_sim]
    dropped, order = len(order) - len(kept), kept`,
});
c('bm25', '낱말 검색', 'BM25 · pg_search', {
  s: '말한 낱말이 들어 있는 영상을 찾는다. 비교용이다.',
  d: `제목은 3배, 채널과 태그는 2배로 쳐 준다. 먼저 kiwi로 조사와 "틀어줘" 같은 말을 뺀다.

기본 검색에서는 쓰지 않고, 화면에서 "BM25만"이나 "하이브리드"를 골랐을 때 쓴다.`,
  f: 'core/hybrid.py:158',
  code: String.raw`def _bm25(self, c, q: str) -> list[int]:
    where = " OR ".join(f"{f} ||| %(q)s::pdb.boost({b})" for f, b in _BOOST.items())
    rows = c.execute(f"SELECT id FROM vs_videos WHERE {where} ORDER BY pdb.score(id) DESC LIMIT {CANDIDATES}", {"q": q}).fetchall()
    return [r[0] for r in rows]`,
});
c('rrf', '순위 합치기', 'RRF · k = 60', {
  s: '낱말 검색과 벡터 검색의 순위를 하나로 합친다. 비교용이다.',
  d: `점수의 단위가 서로 달라 점수 대신 순위를 쓴다. 두 쪽에서 모두 위에 있는 영상이 올라간다. "하이브리드"를 골랐을 때 [[bm25]]와 [[hnsw]] 결과를 합친다.`,
  f: 'core/hybrid.py:183',
  code: String.raw`fused: dict[int, float] = {}
for ranks in (bm, vec):
    for r, i in enumerate(ranks):
        fused[i] = fused.get(i, 0.0) + 1.0 / (RRF_K + r + 1)
order = sorted(fused, key=fused.get, reverse=True)[:CANDIDATES]`,
});
c('reranker', '다시 줄 세우기', 'reranker · 기본 꺼짐', {
  s: '찾은 영상을 질문과 하나씩 다시 비교해 순서를 고친다.',
  d: `질문과 영상을 짝지어 모델에 넣는다. 동시 요청에 약해 기본은 꺼짐이다. 메모리를 아끼려고 처음 쓸 때 모델을 불러온다.`,
  f: 'core/hybrid.py:201',
  code: String.raw`if rerank and self.reranker.enabled and order:
    rs = self.reranker.scores(q, [rows[i][4] for i in order])
    scores = dict(zip(order, rs))
    order = sorted(order, key=scores.get, reverse=True)
    reranked = True`,
});

c('database', '검색 DB', 'ParadeDB · Docker', {
  s: '영상 정보와 검색용 색인을 보관하는 시험용 Postgres.',
  d: `Postgres에 낱말 검색(pg_search)과 벡터 검색(pgvector)이 들어 있는 ParadeDB 이미지를 쓴다. 내 컴퓨터의 Docker에서만 돌고, 바깥에서는 접속할 수 없게 «127.0.0.1:5433» 으로 열었다.

[[index-build|색인]]은 서버를 켜기 전에 따로 만든다.`,
});
c('index-build', '색인 만들기', 'build_index.py', {
  s: '영상 목록을 임베딩하고 표와 색인을 만든다.',
  d: `영상 목록과 모델 이름으로 표시를 만들어 두고, 둘 다 그대로면 다시 만들지 않는다.

서버는 색인을 만들지 않고 상태만 본다. 없으면(«missing») 검색이 503이고, 목록이 바뀌었으면(«stale») 예전 색인으로 찾는다.`,
  f: 'build_index.py:25',
  code: String.raw`path = sys.argv[1] if len(sys.argv) > 1 else os.getenv("VIDEOS_JSON", HERE / "data" / "videos.sample.json")
videos = load_videos(path)
t0 = time.perf_counter()
result = HybridSearch(dsn, get_embedder(), get_reranker(), cache_dir=os.getenv("EMB_CACHE_DIR") or None).build(videos)
print(f"{result}: 영상 {len(videos)}개, {time.perf_counter() - t0:.1f}초")`,
});
c('video-table', '영상 표', 'vs_videos', {
  s: '영상 1개가 1줄이다. 글과 임베딩을 함께 둔다.',
  d: `색인이 2개 붙는다. «vs_bm25» 는 [[bm25]], «vs_hnsw» 는 [[hnsw]]가 쓴다. 공개되지 않은 영상은 넣기 전에 뺀다.`,
  f: 'core/hybrid.py:151',
  code: String.raw`cols = ", ".join(f"({f}::pdb.lindera(korean))" for f in _BOOST)
c.execute(f"CREATE INDEX vs_bm25 ON vs_videos USING paradedb (id, {cols})")
if dim:
    c.execute("CREATE INDEX vs_hnsw ON vs_videos USING hnsw (emb vector_cosine_ops)")`,
});
c('conn-pool', '연결 다시 쓰기', 'DB_POOL_MAX = 8', {
  s: '검색마다 DB에 새로 접속하지 않고 열어 둔 연결을 빌려 쓴다.',
  d: `프로세스마다 8개까지 연다. 다 빌려 갔으면 하나가 돌아올 때까지 최대 10초 기다린다. DB가 다시 켜져 끊긴 연결은 새로 연다.`,
  f: 'core/hybrid.py:59',
  code: String.raw`try:
    c = self._pool.get_nowait()
except queue.Empty:
    with self._pool_lock:
        new = self._pool_open < self._pool_max
        self._pool_open += new
    if not new:
        c = self._pool.get(timeout=10)`,
});

c('answer', '답 읽어 주기', '화면 · 낭독기', {
  s: '한 일을 한두 문장으로 알리고, 화면 낭독기가 읽게 한다.',
  d: `답은 [[rule-answer|정해진 문장]]이거나 [[luna|LLM]]이 쓴 문장이다. 어느 쪽이든 [[live-region|같은 자리]]에 나온다. 늦어지면 [[wait-message|기다리라는 말]]이 먼저 나온다.

실제 화면 낭독기로 읽히는지는 아직 확인하지 않았다.`,
});
c('rule-answer', '정해진 답', '_say()', {
  s: '규칙에 적어 둔 문장에 제목이나 숫자를 채운다.',
  d: `"{title}, 재생합니다."에 영상 제목을 넣는다. [[service-rules]]의 답은 JSON에 있고, [[command-rules]]의 답("볼륨을 올리고, 10초 뒤로 갑니다.")은 코드가 만든다.`,
  f: 'agent_rules.py:115',
  code: String.raw`def _say(rule, **kw) -> str:
    return rule["say"].format(**kw).replace("채널 채널", "채널")  # 이름이 '드라마채널'인 채널`,
});
c('wait-message', '기다림 안내', '300ms', {
  s: '0.3초 안에 답이 없으면 "잠시만요, 확인하고 있어요."를 보여 준다.',
  d: `규칙은 그 전에 끝나므로 주로 [[llm]]을 기다릴 때 나온다. 소리가 없으면 화면을 볼 수 없는 사용자는 말이 들어갔는지 알 수 없다.`,
  f: 'index.html:189',
  code: String.raw`const wait = setTimeout(() => say('잠시만요, 확인하고 있어요.'), 300);  // 규칙은 그 전에 끝나므로 LLM을 기다릴 때만 읽힌다`,
});
c('live-region', '알림 자리', 'aria-live="polite"', {
  s: '글자가 바뀌면 화면 낭독기가 읽도록 표시한 자리.',
  d: `«role="status"» 와 «aria-live="polite"» 를 붙였다. 읽던 말을 끊지 않고 이어서 읽으라는 표시다. 답, 검색 결과 수, 오류가 모두 여기에 나온다.`,
  f: 'index.html:30',
  code: String.raw`<p id="status" role="status" aria-live="polite">준비됨</p>`,
});

c('results', '측정 결과', '12/22 · gpt-6-luna', {
  s: '전부 LLM, 일반 규칙 + LLM, 현재 방식을 같은 말로 비교했다.',
  d: `**전부 LLM**은 모든 말을 LLM에 묻는다. **일반 규칙**은 조작 명령과 정확한 회차 재생만 규칙이 맡는다. **현재**는 구독, 댓글, 타이머, 제목 재생까지 규칙이 맡는다.

글자를 넣은 순간부터 쟀고, 말을 글자로 바꾸는 시간은 빠져 있다. 가짜 도구로 쟀고 팀 서버로는 재지 않았다. 자세한 표는 «docs/에이전트-세방식-비교-11222.md» 에 있다.`,
});
c('r-accuracy', '정확도', '225/225', {
  s: '현재 방식은 대화 225개를 모두 정답과 같게 실행했다.',
  d: `- 전부 LLM: 135/135 (100.0%)
- 일반 규칙 + LLM: 134/135 (99.3%)
- **현재: 225/225 (100.0%)**

**주의:** 규칙은 이 시험 문장을 보고 만들었다. 규칙만으로 끝난 말은 시험 문장에서 89.8%, 나중에 새로 쓴 35문장에서 48.6%(17개)다. 그 17개 중 잘못 실행한 것은 0개다. 실제 사용자의 말로는 재지 않았다.`,
});
c('r-latency', '지연시간', '첫 동작까지', {
  s: '첫 동작은 100번 중 95번이 1.19ms 안에 끝났다.',
  d: `첫 동작까지 걸린 시간이다. 앞은 50%, 뒤는 95%가 끝난 시간이다.

- 전부 LLM: 2.52초 / 5.65초
- 일반 규칙 + LLM: 2.00초 / 5.48초
- **현재: 0.26ms / 1.19ms**

현재 방식에서 가장 늦은 것은 3.47초였다. 대화를 69개로 늘리면 95%가 끝난 시간이 2.47초가 된다. 새 대화에 [[llm]]이 필요한 말이 더 많기 때문이다.`,
});
c('r-concurrency', '동시 요청', '100 · 300 · 1,000명', {
  s: '1,000명이 같은 시각에 말했을 때 1,000명 모두 답을 받았다.',
  d: `답을 받은 사람 수다. 앞에서부터 100명, 300명, 1,000명일 때다.

- 전부 LLM: 100 / 21 / 13명
- 일반 규칙 + LLM: 100 / 132 / 263명
- **현재: 100 / 300 / 1,000명**

실패는 거의 모두 [[rate-limit]] 때문이다. 1,000명일 때 현재 방식은 877명을 규칙이, 123명을 LLM이 끝냈다.`,
});
c('r-cost', '가격', '말 1,000번 $0.0187', {
  s: '말 1,000번에 현재 $0.0187, 전부 LLM은 $0.3136이다.',
  d: `- 전부 LLM: $0.3136
- 일반 규칙 + LLM: $0.2378
- **현재: $0.0187**

**가격은 정확하지 않을 수 있다.** 쓴 토큰 수에 [[luna]]의 단가를 곱한 계산값이고 실제 청구액과 대조하지 않았다.`,
});
c('r-fewer-calls', 'LLM 호출 줄이기', '2.2번 → 1.2번', {
  s: '영상 1개를 트는 말의 답이 4.40초에서 2.03초로 줄었다.',
  d: `[[after-play]]를 넣기 전과 뒤를 비교했다. LLM을 써서 영상 1개를 튼 대화 50개의 값이다.

- 50%가 끝난 시간: 4.40초 → 2.03초
- 95%가 끝난 시간: 8.13초 → 4.41초
- 대화 1,000개 가격: $0.3452 → $0.1844 (계산값)

영상이 나오기까지의 시간은 줄지 않았다. 다른 측정 결과의 "현재" 값에는 이 개선이 들어 있지 않다.`,
});
