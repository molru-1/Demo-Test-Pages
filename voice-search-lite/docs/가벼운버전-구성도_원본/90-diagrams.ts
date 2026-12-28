dia('voice', {
  rows: ['speech api rules llm', '. answer tools .', 'results . search database'],
  edges: ['speech -> api : 글자', 'api -> rules : 먼저', 'rules -> llm : 모르는 말', 'rules -> tools : 아는 말', 'llm -> tools : 고른 도구 !vh', 'tools -> answer : 한 일', 'tools ~> search : 영상 찾기', 'search ~> database : 1초마다 확인'],
  steps: [
    '[[speech|말]]이 글자가 되어 [[api-agent]]로 간다.',
    '[[rules]]이 먼저 본다. 말 전체를 알아들으면 바로 실행한다.',
    '모르는 말은 [[llm]]이 맡는다. 영상을 찾는 말이면 [[prelook|검색 결과]]를 함께 보낸다.',
    '규칙과 LLM 모두 같은 [[tools|도구]]를 부른다. 영상은 [[search]]가 찾는다.',
    '한 일을 [[answer|답]]으로 알린다.',
  ],
});
dia('speech', {
  rows: ['mic-button web-speech api text-input', '. server-stt . .'],
  edges: ['mic-button -> web-speech : 브라우저로', 'web-speech -> api : 글자', 'mic-button ~> server-stt : 녹음 파일 !vh', 'server-stt ~> api : 글자 !hv', 'text-input ~> api : 글자'],
});
dia('api', {
  rows: ['speech api-agent rules', 'server-stt api-intent command-rules', 'api-stt api-search search'],
  edges: ['speech -> api-agent : 글자', 'api-agent -> rules : 말 한마디', 'api-stt ~> server-stt : 음성', 'api-intent ~> command-rules : 명령인가', 'api-intent ~> api-search : 검색어', 'api-search ~> search : 64개까지'],
  groups: ['api-intent api-search : 이전 방식'],
});
dia('rules', {
  rows: ['api-agent clause-split command-rules tools', '. all-or-nothing service-rules rule-calc', '. llm . .'],
  edges: ['api-agent -> clause-split : 말', 'clause-split -> command-rules : 조각마다', 'command-rules -> tools : 맞으면', 'command-rules ~> service-rules : 없으면', 'service-rules ~> rule-calc : 숫자 · 영상', 'rule-calc -> tools : 정해지면', 'service-rules ..> all-or-nothing : 모르면', 'all-or-nothing ..> llm : 말 전체'],
  groups: ['command-rules service-rules : JSON으로 고치는 곳'],
  steps: [
    '[[clause-split]]가 "볼륨 올리고 멈춰 줘"를 두 조각으로 나눈다.',
    '조각마다 [[command-rules]]을 먼저 보고, 없으면 [[service-rules]]을 본다.',
    '숫자나 영상을 정해야 하면 [[rule-calc]]가 맡는다.',
    '한 조각이라도 모르면 [[all-or-nothing|아무것도 실행하지 않고]] [[llm]]에 넘긴다.',
  ],
});
dia('llm', {
  rows: ['. . rate-limit . .', 'rules prelook luna after-play answer', '. . tool-loop tools .'],
  edges: ['rules -> prelook : 모르는 말', 'prelook -> luna : 말 + 검색 결과', 'luna -> tool-loop : 고른 도구', 'tool-loop -> tools : 실행', 'tools -> after-play : 영상 틂', 'after-play -> answer : 바로 답', 'luna ..> rate-limit : 넘으면 거절'],
});
dia('tools', {
  rows: ['llm . video-tools search', 'rules arg-check player-tools .', '. confirm-lock social-tools .'],
  edges: ['rules -> arg-check : 도구와 값', 'arg-check -> video-tools : 통과 !vh', 'arg-check -> player-tools : 통과', 'arg-check ~> confirm-lock : 후원', 'confirm-lock ~> social-tools : 동의하면', 'video-tools ~> search : 검색어'],
  groups: ['llm rules : 부르는 쪽'],
});
dia('search', {
  rows: ['. . . . memory-copy .', 'api-search episode batching embedding compare cutoff', '. . . bm25 rrf reranker'],
  edges: ['api-search -> episode : 검색어', 'episode -> batching : 회차 없음', 'batching -> embedding : 한 묶음', 'embedding -> compare : 숫자 384개', 'compare -> cutoff : 20개', 'memory-copy ~> compare : 영상 벡터', 'compare ~> rrf : 순위', 'bm25 ~> rrf : 순위', 'rrf ~> reranker : 켰을 때'],
  groups: ['bm25 rrf reranker : 비교할 때만 쓰는 단계'],
  steps: [
    '[[episode|작품과 회차]]를 알면 여기서 끝난다.',
    '아니면 동시에 들어온 질문을 [[batching|묶어]] [[embedding|숫자 384개]]로 바꾼다.',
    '[[memory-copy|메모리에 올려 둔]] 영상 전체와 [[compare|비교해]] 가까운 20개를 고른다.',
    '[[cutoff]]보다 낮은 것을 빼고 위에서 5개를 돌려준다.',
  ],
});
dia('database', {
  rows: ['embedding index-build video-table .', '. bm25 conn-pool .', '. . memory-copy compare'],
  edges: ['embedding ~> index-build : 숫자 목록', 'index-build -> video-table : 표 · 색인', 'bm25 ~> conn-pool : 낱말', 'memory-copy -> conn-pool : 1초마다', 'conn-pool -> video-table : 조회', 'memory-copy -> compare : 영상 벡터'],
});
dia('answer', {
  rows: ['rules rule-answer live-region', 'llm wait-message .'],
  edges: ['rules -> rule-answer : 한 일', 'rule-answer -> live-region : 문장', 'llm ~> wait-message : 0.3초 넘으면', 'wait-message ~> live-region : 안내 !hv'],
});
dia('results', {
  rows: ['search r-speed r-resource r-search-accuracy', 'rules r-accuracy r-latency r-cost', 'rate-limit r-concurrency after-play r-fewer-calls'],
  edges: ['search ~> r-speed : 원본과 비교', 'rules ~> r-accuracy : 세 방식', 'rate-limit ..> r-concurrency : 실패 까닭', 'after-play ~> r-fewer-calls : 넣은 뒤'],
  groups: ['r-speed r-resource r-search-accuracy : 검색 12/23', 'r-accuracy r-latency r-cost : 에이전트 세 방식 12/22'],
});
