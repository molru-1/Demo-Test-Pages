c('voice', '가벼운 버전 구성도', 'voice-search-lite', {
  s: '말 한마디가 규칙이나 LLM을 거쳐 영상 재생과 답으로 바뀌는 길.',
  d: `사용자가 [[speech|말하면]] 글자가 되어 [[api|서버]]로 간다. [[rules]]이 먼저 보고, 맞는 규칙이 없는 말만 [[llm]]이 맡는다. 둘 다 같은 [[tools|도구]]를 불러 일을 하고, 한 일을 [[answer|답]]으로 읽어 준다.

규칙을 먼저 두는 까닭은 시간과 요금이다. 규칙이 말 1번을 처리한 시간은 최대 2.63ms이고 AI 요금은 0원이다.

원본(«voice-search-fix»)과 다른 곳은 [[search]]와 [[database]]다. 동시에 들어온 질문을 [[batching|묶어서]] 계산하고, 영상 벡터를 [[memory-copy|서버 메모리]]에 올려 두고 비교한다. 측정값은 [[results]]에 있다.

**가짜인 부분:** 재생, 구독, 후원, 시청 기록은 [[tools|가짜 도구]]가 답한다. 영상 목록도 가짜 60개다.`,
});

c('speech', '말하기', '마이크 → 글자', {
  s: '마이크로 받은 말을 글자로 바꿔 서버에 보낸다.',
  d: `[[mic-button|말하기 버튼]]을 누르면 [[web-speech|브라우저]]나 [[server-stt|서버]] 중 고른 쪽이 말을 글자로 바꾼다. 마이크를 쓸 수 없으면 [[text-input|글자로 입력]]한다.

지금까지의 [[results|측정]]은 모두 글자를 넣은 순간부터 잰 것이다. 말을 글자로 바꾸는 시간은 들어 있지 않다. 마이크는 합성 목소리 녹음으로 확인했고, 사람 목소리로는 확인하지 않았다.`,
});
c('mic-button', '말하기 버튼', 'aria-pressed', {
  s: '한 번 누르면 듣기 시작하고, 다시 누르면 끝낸다.',
  d: `누른 상태를 «aria-pressed» 로 표시해 화면 낭독기가 읽을 수 있게 했다. 버튼 글자도 "말하기"와 "그만 듣기"로 바뀐다.

고른 방식에 따라 [[web-speech]]나 [[server-stt]]로 넘어간다.`,
  f: 'index.html:277',
  code: String.raw`$('mic').onclick = async () => {
  if ($('mic').getAttribute('aria-pressed') === 'true') {   // 두 번째 클릭: 끝
    stopAt = performance.now();
    if (listening) listening.stop();
    if (recorder && recorder.state === 'recording') recorder.stop();
    return;
  }
  $('heard').textContent = '-'; $('interim').textContent = '';
  if (mode() === 'web') startWebSpeech(); else startRecording();
};`,
});
c('web-speech', '브라우저 음성 인식', 'Web Speech API', {
  s: '브라우저에 들어 있는 기능으로 말을 글자로 바꾼다.',
  d: `마이크의 자동 음량을 켜고 같은 소리를 인식기 2개에 넣는다. 하나는 말이 멎으면 바로 끝나서 빠르고, 하나는 말하다 쉬어도 이어 듣는다. 듣는 코드는 «stt-lite/listen.js» 에 있고 음성 인식 샘플과 같이 쓴다.

합성 목소리 녹음 432개에서 정확히 알아들은 비율은 브라우저 기본 방식이 62.0%, 이 방식이 85.4%였다. 사람 목소리로는 재지 않았다.

마이크 설정을 못 바꾸는 브라우저(Safari, 안드로이드 Chrome)에서는 기본 방식으로 듣는다. 이 기능이 없으면 [[server-stt|서버 STT]]나 [[text-input|글자 입력]]을 쓰라고 안내한다.`,
  f: 'index.html:291',
  code: String.raw`async function startWebSpeech() {
  if (!SR) return say('이 브라우저는 Web Speech 음성 인식을 지원하지 않아요. 서버 STT를 고르거나 글자로 찾으세요.');
  setPressed(true);
  listening = listen({ onStart: () => say('듣고 있습니다. 말씀해 주세요.'), onText: t => { $('interim').textContent = t; } });
  const r = await listening.done;`,
});
c('server-stt', '서버 음성 인식', 'STT_ENGINE', {
  s: '녹음한 음성 파일을 서버로 보내 글자로 바꾼다.',
  d: `엔진은 환경 변수 «STT_ENGINE» 으로 고른다.

- «openai»: OpenAI 형식의 외부 서비스
- «faster-whisper»: 내 컴퓨터에서 실행

기본은 꺼짐이다. 꺼져 있으면 [[api-stt]]가 503으로 답한다. 팀에서 쓸 음성 인식 서비스는 아직 정하지 않았다.`,
  f: 'core/stt.py:28',
  code: String.raw`def transcribe(audio: bytes, filename: str, content_type: str | None, language: str = "ko") -> tuple[str, str, float]:
    """(글자, 엔진 이름, 처리 ms)를 돌려준다."""
    engine = engine_name()
    t0 = time.perf_counter()
    if engine == "openai":
        base = (os.getenv("STT_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        key = os.getenv("STT_API_KEY")
        if not key:
            raise STTUnavailable("STT_API_KEY가 없어요")`,
});
c('text-input', '글자 입력', '마이크 대신', {
  s: '마이크를 쓸 수 없을 때 같은 말을 글자로 넣는다.',
  d: `음성으로 들어온 글자와 똑같은 길로 간다. 그래서 마이크 없이도 [[rules]]과 [[llm]]을 시험할 수 있다. 에이전트의 브라우저 확인은 이 입력으로 했다.`,
  f: 'index.html:269',
  code: String.raw`$('text-form').onsubmit = e => { e.preventDefault(); handle($('q').value, '글자'); };`,
});

c('api', '서버', 'FastAPI · app.py', {
  s: '글자나 음성을 받아 맞는 코드로 넘기는 입구.',
  d: `주소가 4개 있다. 기본 화면은 [[api-agent]]를 쓰고, "이전 방식"을 고르면 [[api-intent]]와 [[api-search]]를 차례로 부른다.

[[api-agent]]는 테스트 화면 전용이다. 나머지 3개는 팀 서버에 옮길 수 있게 한 묶음(«router»)으로 나눠 두었다.`,
});
c('api-stt', '음성 받기', 'POST /api/stt', {
  s: '음성 파일을 받아 글자를 돌려준다.',
  d: `10MB보다 큰 파일은 413으로 거절한다. 실제 변환은 [[server-stt]]가 한다.

변환은 작업 스레드에서 돌린다. 서버의 주 흐름에서 바로 돌리면 그동안 다른 요청이 모두 멈추기 때문이다.`,
  f: 'app.py:165',
  code: String.raw`@router.post("/stt", response_model=STTResponse)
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
    return STTResponse(text=text, engine=engine, took_ms=ms)`,
});
c('api-agent', '에이전트에 말하기', 'POST /api/agent', {
  s: '말 한마디를 받아 실행한 일과 답을 돌려준다.',
  d: `대화 번호(«session»)가 같으면 앞에서 한 말을 기억한다. 그래서 "닥터 하늘 일 회 틀어줘" 다음에 "다음 화 틀어줘"가 통한다. 대화는 50개까지 기억하고 오래 안 쓴 것부터 지운다.

테스트 화면 1개용이라 한 번에 한 마디씩 처리한다. 여러 명이 쓰려면 대화마다 따로 잠가야 한다. 안에서는 [[rules]] → [[llm]] 순서로 처리한다.`,
  f: 'app.py:212',
  code: String.raw`@app.post("/api/agent")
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
            answer = "요청이 몰려 답하지 못했어요. 1분 뒤에 다시 말해 주세요." if "HTTP 429" in error else "AI가 답하지 못했어요. 다시 말해 주세요."`,
});
c('api-intent', '말 판단', 'POST /api/intent', {
  s: '말이 명령인지 검색인지 나눠 준다. 이전 방식에서 쓴다.',
  d: `[[command-rules]]로 명령을 찾고, 남는 말은 검색어로 본다. 둘이 섞인 말도 나눈다.

규칙으로 판단이 안 될 때 LLM에 묻는 기능이 있지만 기본은 꺼짐(«LLM_PROVIDER=off»)이다. 이 LLM은 판단만 하고, 스스로 도구를 쓰는 [[llm|에이전트]]와는 다르다.`,
  f: 'app.py:146',
  code: String.raw`@router.post("/intent")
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
    return out`,
});
c('api-search', '영상 찾기', 'POST /api/search', {
  s: '검색어를 받아 영상 목록을 돌려준다.',
  d: `들어온 요청을 두 줄로 나눠 세운다.

- **기본 검색**(벡터): 64개까지 함께 받는다. 스레드를 쓰지 않고 [[batching|묶어서]] 계산하므로 많이 모일수록 1개당 계산 시간이 준다.
- [[bm25|낱말 검색]], 하이브리드, [[reranker|다시 줄 세우기]]: 3개까지다(«SEARCH_MAX_CONCURRENT»). DB나 큰 모델을 기다리는 동안 다른 요청이 멈추지 않게 작업 스레드에서 돌린다.

자리가 없으면 1.5초까지 기다리고, 그래도 없으면 503과 "검색이 몰리고 있어요"로 답한다. [[api-agent]]는 같은 검색 함수를 직접 불러서 이 줄을 거치지 않는다.`,
  f: 'app.py:115',
  code: String.raw`@router.post("/search", response_model=SearchResponse)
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
        slots.release()`,
});
