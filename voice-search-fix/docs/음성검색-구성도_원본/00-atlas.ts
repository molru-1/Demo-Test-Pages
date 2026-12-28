// 음성 검색·에이전트 구성도. 고친 뒤 레포 폴더에서: node build.ts <diagram-atlas 폴더>
atlas({
  title: '음성 검색 구성도',
  kicker: 'voice-search-fix / 말 → 규칙 · LLM → 도구 → 답',
  note: '2026-12-24 voice-search-fix 소스 기준. 재생·구독·후원·시청 기록은 가짜 데이터이고, 팀 서비스의 확정 구성이 아니다. 가격은 계산값이라 실제 청구액과 다를 수 있다.',
  searchHint: '개념 검색 — 예: 회차, LLM, 댓글   ( / 키로 바로 입력 )',
  files: {
    'index.ts': { id: 'speech', path: 'voice-search-fix/index.ts' },
    'index.html': { id: 'live-region', path: 'voice-search-fix/index.html' },
    'app.py': { id: 'api', path: 'voice-search-fix/app.py' },
    'agent.py': { id: 'llm', path: 'voice-search-fix/agent.py' },
    'agent_rules.py': { id: 'rules', path: 'voice-search-fix/agent_rules.py' },
    'agent_rules.json': { id: 'service-rules', path: 'voice-search-fix/agent_rules.json' },
    'agent_bench.py': { id: 'tools', path: 'voice-search-fix/agent_bench.py' },
    'build_index.py': { id: 'index-build', path: 'voice-search-fix/build_index.py' },
    'core/intent.py': { id: 'command-rules', path: 'voice-search-fix/core/intent.py' },
    'core/command_rules.json': { id: 'command-rules', path: 'voice-search-fix/core/command_rules.json' },
    'core/search.py': { id: 'search', path: 'voice-search-fix/core/search.py' },
    'core/hybrid.py': { id: 'search', path: 'voice-search-fix/core/hybrid.py' },
    'core/models.py': { id: 'embedding', path: 'voice-search-fix/core/models.py' },
    'core/stt.py': { id: 'server-stt', path: 'voice-search-fix/core/stt.py' },
    'core/llm.py': { id: 'api-intent', path: 'voice-search-fix/core/llm.py' },
  },
});

tree(`
voice :map #256
  speech :signal #205
    mic-button :cursor
    web-speech :globe
    server-stt :server
    text-input :keyboard
  api :route #232
    api-stt =STT
    api-agent :people
    api-intent :filter
    api-search :search
  rules :list #150
    clause-split :diff
    command-rules :sliders
    service-rules :table
    rule-calc :cog
    all-or-nothing :scale
  llm =LLM #285
    prelook :zap
    luna :cloud
    tool-loop :loop
    after-play :flag
    rate-limit :gauge
  tools :puzzle #55
    video-tools :window
    player-tools :sliders
    social-tools :people
    arg-check :check
    confirm-lock :lock
  search :search #180
    episode :hash
    embedding :chip
    hnsw =HNSW
    cutoff :filter
    bm25 =BM25
    rrf =RRF
    reranker :scale
  database :database #25
    index-build :cog
    video-table :table
    conn-pool :plug
  answer :eye #340
    rule-answer :pencil
    wait-message :timer
    live-region :eye
  results :gauge #90
    r-accuracy :check
    r-latency :clock
    r-concurrency :people
    r-cost =$
    r-fewer-calls :flag
`);
