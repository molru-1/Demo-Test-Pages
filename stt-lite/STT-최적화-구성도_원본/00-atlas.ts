// 가벼운 음성 인식 구성도. 고친 뒤 레포 폴더에서: node build.ts <diagram-atlas 폴더>
atlas({
  title: 'STT 최적화 구성도',
  kicker: 'stt-lite / 버튼 → 마이크 → 인식기 2개 → 결과',
  note: '2026-12-24 stt-lite/index.ts, listen.ts 기준. 숫자는 12-23에 맥(M5) · Chrome 152 · 합성 목소리로 잰 값이고, 사람 목소리로는 아직 재지 않았다. 표 전체는 stt-lite/README.md 에 있다.',
  searchHint: '개념 검색 — 예: 잡음, 1.5초, 아이폰   ( / 키로 바로 입력 )',
  files: { 'listen.ts': { id: 'start', path: 'stt-lite/listen.ts' }, 'index.ts': { id: 'answer', path: 'stt-lite/index.ts' }, 'index.html': { id: 'status-line', path: 'stt-lite/index.html' } },
});

tree(`
stt :map #256
  start :cursor #205
    quiet-media :sliders
    track-check :check
    permission :lock
    basic-mode :box
  mic :signal #150
    agc =AGC
    rate =48k
    ns =NS
    ec =EC
  pair :swap #285
    one :zap
    long :loop
    google :cloud
    stop-rule :timer
    time-limit :clock
  choose :filter #55
    first-wins :flag
    command-pick :list
    misheard :pencil
    interim :stack
  answer :eye #340
    status-line :user
    messages :warning
    compare :scale
  results :gauge #95
    r-level :signal
    r-noise :cloud
    r-pause :clock
    r-video :monitor
    r-time :timer
    r-cost :cpu
    r-words :list
    r-limits :flag
  dropped :trash #0
    d-comp :box
    d-rise :gauge
    d-gain :sliders
    d-lowcut :filter
    d-ai :chip
    d-phrases :book
  browsers :window #232
    b-chrome :check
    b-safari :box
    b-firefox :stop
    b-iphone :warning
`);
