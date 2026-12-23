c('rules', '규칙', 'agent_rules.py · quick()', {
  s: '미리 적어 둔 문장 모양과 맞으면 LLM 없이 바로 실행한다.',
  d: `말을 [[clause-split|나누고]], 조각마다 [[command-rules]]과 [[service-rules]]에 맞춰 본다. 숫자나 영상을 정해야 하면 [[rule-calc|계산 함수]]를 거친다. [[all-or-nothing|한 조각이라도 모르면]] 말 전체를 [[llm]]에 넘긴다.

알아듣는 말은 JSON 파일 2개에 있다. 말을 추가할 때는 JSON을 고치고, 같은 파일에 적은 예문을 시험이 자동으로 확인한다.`,
  f: 'agent_rules.py:320',
  code: String.raw`def quick(text: str, tools, read=None, found=()) -> tuple[list[tuple[str, dict]], str, list[str]] | None:
    """(부를 도구들, 할 답, 답에서 읽어 준 영상들). LLM이 맡아야 하면 None."""
    t = Turn(tools, read or tools.run, list(found))
    text = text.strip(" .!?~")
    if done := _apply(t, text, True) or _commands(t, _clean(text)):
        return *done, []
    calls, says = [], []
    for clause in _clauses(_clean(text)):  # 하나라도 모르면 전부 LLM에 맡긴다. 반만 하면 안 된다
        clause = re.sub(rf"({'|'.join(_ENDINGS)})고$", lambda m: _ENDINGS[m[1]], _verb_base(_clean(clause)))
        done = _commands(t, clause) or _apply(t, clause, False)
        if done is None:
            return None
        calls += done[0]
        says.append(done[1])
    return (calls, " ".join(dict.fromkeys(says)), t.listed) if says else None`,
});
c('clause-split', '문장 나누기', '_split() · kiwi', {
  s: '"볼륨 올리고 10초 뒤로"를 두 가지 일로 나눈다.',
  d: `한국어 분석기 kiwi로 동사 뒤의 "고"를 찾아 자른다. "그리고"와 쉼표에서도 자른다.

자른 뒤 "올리고"는 "올려"로 바꿔 [[command-rules]]에 맞춘다. 이 바꿈표도 JSON에 있다.`,
  f: 'core/intent.py:124',
  code: String.raw`def _split(text: str) -> list[str]:
    """'올리고', '멈추고'처럼 동사+고(EC)에서 자르고, '그리고'·쉼표로도 자른다."""
    parts = []
    for chunk in _SPLIT_WORDS.split(text):
        cut, last = [], 0
        toks = _kiwi.tokenize(chunk)
        for i, t in enumerate(toks):
            if t.tag == "EC" and t.form in ("고", "고서") and i and toks[i - 1].tag in ("VV", "VX", "VA", "XSV"):
                cut.append(chunk[last:t.start + t.len])
                last = t.start + t.len
        cut.append(chunk[last:])
        parts += [p.strip() for p in cut if p.strip()]
    return parts`,
});
c('command-rules', '조작 명령 규칙', 'core/command_rules.json', {
  s: '볼륨, 자막, 배속, 10초 이동, 멈춤 같은 말 23개.',
  d: `규칙마다 알아듣는 말(«match»), 실행할 명령(«command»), 값(«args»), 예문(«examples»)이 있다. 빈칸은 띄어도 붙여도 맞는다. "멈춰줘"와 "멈춰 줘"가 모두 멈춤이다.

23개 중 3개(이동 시간, 배속, 몇 번째)는 말한 숫자를 [[rule-calc|계산]]해야 해서 코드가 값을 만든다. 맞은 명령은 [[player-tools|플레이어 조작]]이 된다.`,
  f: 'core/command_rules.json:14',
  code: String.raw`{"command": "volume", "args": {"step": -1}, "match": "^(?:볼륨|소리|음량) (?:을|를)? (?:좀|더|조금)? (?:작게|줄여|내려|낮춰|다운)", "examples": ["볼륨 줄여 줘", "소리를 조금 작게"]},
{"command": "mute", "args": {"on": true}, "match": "^(?:음소거(?! (?:해제|풀어|꺼))|소리 (?:꺼|끄|없애)|조용히)", "examples": ["음소거 해 줘", "소리 꺼 줘"]},
{"command": "mute", "args": {"on": false}, "match": "^(?:음소거 (?:해제|풀어|꺼)|소리 (?:켜|다시))", "examples": ["음소거 해제", "소리 켜 줘"]},`,
});
c('service-rules', '서비스 규칙', 'agent_rules.json', {
  s: '구독, 댓글, 타이머, 제목 재생 같은 말 43개.',
  d: `규칙마다 부를 [[tools|도구]](«tool»)와 읽어 줄 답(«say»)까지 적혀 있다. 위에 있는 규칙이 먼저다.

43개 중 27개는 [[rule-calc|계산 함수]]가 필요하고, 나머지는 JSON만으로 끝난다.`,
  f: 'agent_rules.json:29',
  code: String.raw`{"do": "timer", "tool": "set_sleep_timer", "say": "{minutes}분 뒤에 끌게요.",
 "match": ["(?:{시} 시간(?P<half> 반)?)? (?:{수} 분)? (?:뒤에|후에|있다가|이따가) (?:영상 |재생 )?(?:꺼|멈춰|정지 해|종료 해){줘}",
           "(?:타이머|꺼짐 예약|취침 예약) (?:{시} 시간(?P<half> 반)?)? (?:{수} 분)?(?:으로)? (?:맞춰|설정 해|설정|해|켜|예약 해){줘}"],`,
});
c('rule-calc', '계산 함수', 'do_○○()', {
  s: '숫자를 읽거나 영상을 하나로 정해야 하는 규칙을 맡는다.',
  d: `"한 시간 반 뒤에 꺼 줘"는 90분으로, "3만 5천 원"은 35,000원으로 바꾼다.

제목으로 트는 말은 [[search|검색]]한 뒤, 말한 낱말이 제목이나 채널에 모두 있는 영상이 **딱 1개**일 때만 튼다. 0개거나 2개 이상이면 규칙이 고르지 않고 [[llm]]에 넘긴다.`,
  f: 'agent_rules.py:222',
  code: String.raw`def do_play(t, rule, m, text):
    hits = t.search(m["x"])
    if hits == [] and t.episode(m["x"]):
        return [], "그 회차는 없어요."
    return _start(t, rule, hits[0]) if hits and len(hits) == 1 else None`,
});
c('all-or-nothing', '전부 알아야 실행', '반만 하지 않기', {
  s: '한 조각이라도 모르면 아무것도 실행하지 않고 LLM에 넘긴다.',
  d: `"좋아요 누르고 신나는 거 틀어줘"에서 앞부분만 실행하면 나머지 부탁이 빠진다. 그래서 [[clause-split|나눈 조각]]을 모두 알아들었을 때만 실행한다. 영상 검색처럼 보기만 하는 일은 확인하느라 먼저 할 수 있다.

"신나는 거"처럼 제목이 아니라 느낌을 말한 것도 규칙이 고르지 않는다.`,
  f: 'agent_rules.py:326',
  code: String.raw`calls, says = [], []
for clause in _clauses(_clean(text)):  # 하나라도 모르면 전부 LLM에 맡긴다. 반만 하면 안 된다
    clause = re.sub(rf"({'|'.join(_ENDINGS)})고$", lambda m: _ENDINGS[m[1]], _verb_base(_clean(clause)))
    done = _commands(t, clause) or _apply(t, clause, False)
    if done is None:
        return None
    calls += done[0]
    says.append(done[1])`,
});

c('llm', 'LLM 에이전트', 'agent.py · Agent.say()', {
  s: '규칙에 없는 말을 외부 AI가 읽고 필요한 도구를 고른다.',
  d: `영상을 찾는 말이면 [[prelook|먼저 검색]]해서 결과를 함께 보낸다. [[luna]]가 도구를 고르면 실행하고 결과를 다시 보내는 일을 [[tool-loop|되풀이]]한다. 영상 1개를 튼 것으로 끝나는 말은 [[after-play|바로 답한다]].

규칙이 한 일도 LLM이 한 것과 같은 모양으로 대화에 남긴다. 그래서 LLM이 앞에서 무슨 일이 있었는지 안다.`,
});
c('prelook', '먼저 검색', 'lookup()', {
  s: 'LLM이 첫 번째로 부를 검색을 미리 해서 함께 보낸다.',
  d: `"틀어줘", "찾아줘"처럼 영상을 찾는 말이 분명할 때만 한다. LLM에게 "검색해"라는 답을 받는 1번을 덜 기다린다.

관계없는 검색 결과를 넣으면 LLM이 헷갈린다. 코드에 남긴 기록으로는 45개 중 3~4개가 틀렸다. "저번에 보던 거"는 검색 대신 시청 기록을 본다.`,
  f: 'agent.py:167',
  code: String.raw`def lookup(text: str) -> tuple[str, dict] | None:
    """LLM이 첫 번째로 부를 만한 조회."""
    s = parse(text).search
    if not s or not _WANTS_VIDEO.search(text) or _OTHER_TOOL.search(text):
        return None
    if s.slots.get("history"):
        return "get_history", {}
    return ("search_videos", {"query": s.query}) if s.inferable and s.query else None`,
});
c('luna', 'gpt-6-luna', '외부 AI · 게이트웨이', {
  s: '쓰는 모델은 이것 1개다. 말을 읽고 부를 도구와 답을 정한다.',
  d: `주소, 키, 모델 이름은 «.env» 에만 둔다. OpenAI 형식이라 설정만 바꾸면 다른 서비스로 옮길 수 있다.

1번 물어보면 100번 중 50번이 1.89초, 95번이 3.32초 안에 답했다. 단가는 100만 토큰에 입력 $0.11, 출력 $0.55다. 요금은 [[r-cost]], 호출 한도는 [[rate-limit]]에 있다.`,
  f: 'agent.py:136',
  code: String.raw`return {"url": os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions",
        "headers": {"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"},
        "json": {"model": os.environ["LLM_MODEL"], "messages": messages, "tools": tools, "temperature": 0, "max_tokens": 2048,
                 **json.loads(os.getenv("LLM_EXTRA_BODY") or "{}")}}  # 서비스마다 다른 옵션`,
});
c('tool-loop', '도구 반복', 'MAX_STEPS = 6', {
  s: 'LLM이 고른 도구를 실행하고 결과를 돌려주기를 최대 6번 한다.',
  d: `LLM이 도구를 더 부르지 않고 글로 답하면 끝난다. 6번 안에 끝나지 않으면 "요청을 끝내지 못했어요"라고 답한다.

도구가 실패하면 오류를 LLM에게 돌려줘 고치게 한다. 값은 [[arg-check|실행 전에 확인]]한다.`,
  f: 'agent.py:213',
  code: String.raw`for _ in range(MAX_STEPS):
    m = self.llm(self.messages)
    if not m.get("tool_calls"):
        self.messages.append({"role": "assistant", "content": m.get("content") or ""})
        return (m.get("content") or "").strip()
    if self._run(m) and not asked and (done := after_play(text, self.tools, m["tool_calls"])):
        return self._answer(done)  # 답 문장만 만들려고 LLM을 한 번 더 기다리지 않는다
return "요청을 끝내지 못했어요. 다시 말해 주세요."`,
});
c('after-play', '재생 뒤 바로 답', 'after_play()', {
  s: '영상 1개를 튼 뒤 답 문장을 만들려고 LLM을 또 부르지 않는다.',
  d: `"○○, 재생합니다"는 [[rule-answer|정해진 문장]]으로 답할 수 있다. "틀고 삼십 분 뒤에 꺼 줘"처럼 다른 부탁이 섞였을 수 있으면 LLM이 이어서 한다.

줄어든 시간과 가격은 [[r-fewer-calls]]에 있다.`,
  f: 'agent_rules.py:294',
  code: String.raw`def after_play(text: str, tools, calls: list[dict]) -> str | None:
    """영상 하나 트는 것이 전부인 말이면, LLM이 고른 영상을 튼 뒤 읽어 줄 답. 확실하지 않으면 None이고 LLM이 이어서 한다."""
    m = _JUST_PLAY.fullmatch(_clean(text))
    if len(calls) != 1 or calls[0]["function"]["name"] != "play_video" or not m or _MORE.search(m["x"]):
        return None
    if any(k.tag == "EC" for k in _kiwi.tokenize(m["x"].replace("말고", ""))) or parse(text).commands:
        return None  # '틀어서 …', '틀면서 …', '틀었다가 …'
    start = json.loads(calls[0]["function"]["arguments"]).get("start_seconds")
    return _SAY["history" if start else "play"].format(**tools.videos[tools.playing])`,
});
c('rate-limit', '호출 한도', '1분 300번 · HTTP 429', {
  s: 'LLM은 1분에 300번까지만 부를 수 있고, 넘으면 거절된다.',
  d: `거절되면 화면에 "요청이 몰려 답하지 못했어요. 1분 뒤에 다시 말해 주세요."라고 답한다.

여러 명이 같이 말할 때 LLM 방식이 실패한 까닭이 이것이다. [[r-concurrency|동시 요청 시험]]의 실패 2,171명 중 2,170명이 이 한도에 걸렸다. [[rules]]이 많이 맡을수록 한도에 덜 닿는다.`,
});
