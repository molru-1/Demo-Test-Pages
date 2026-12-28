dia('stt', {
  rows: [
    'start    mic     pair choose answer',
    'browsers dropped .    .      results',
  ],
  edges: [
    'start -> mic : 마이크 열기',
    'mic -> pair : 같은 소리',
    'pair -> choose : 글자 후보',
    'choose -> answer : 고른 말',
    'browsers ~> start : 되는 방식',
    'dropped ~> mic : 대신 고름',
    'answer ~> results : 재 보기',
  ],
  groups: ['start mic pair choose answer : 버튼을 누를 때마다 지나가는 길'],
  steps: [
    '버튼을 누르면 [[quiet-media|영상 소리를 1/5로 줄이고]], [[track-check|이 브라우저가 마이크 트랙을 받는지]] 확인한다.',
    '[[agc|자동 음량]]만 켠 마이크를 연다. [[ns|잡음 제거]]는 켜면 더 틀려서 끈다.',
    '같은 소리를 [[one]]와 [[long]]에 함께 넣는다.',
    '[[first-wins|문장이 끝난 말이면 빠른 쪽을 바로 쓰고]], 덜 끝난 말이면 이어 듣는 쪽을 기다린다.',
    '후보 3개 가운데 [[command-pick|명령과 딱 맞는 것]]이 있으면 그것을 쓴다.',
    '[[status-line|스크린 리더가 결과를 읽고]], 영상 소리가 되돌아온다.',
  ],
});
dia('start', {
  rows: [
    'quiet-media track-check permission mic',
    '.           basic-mode  .          .',
  ],
  edges: [
    'quiet-media -> track-check : 소리 줄인 뒤',
    'track-check -> permission : 트랙을 받음',
    'permission -> mic : 허용',
    'track-check ~> basic-mode : 못 받음',
  ],
});
dia('mic', {
  rows: [
    'permission agc rate pair',
    '.          ns  ec   quiet-media',
  ],
  edges: [
    'permission -> agc : 마이크 소리',
    'agc -> rate : 키운 소리',
    'rate -> pair : 트랙 하나',
    'ec ..> quiet-media : 대신 하는 일',
  ],
  groups: ['ns ec : 꺼 두는 설정'],
});
dia('pair', {
  rows: [
    'mic one       google     choose',
    '.   long      .          .',
    '.   stop-rule time-limit .',
  ],
  edges: [
    'mic -> one : 같은 소리',
    'mic -> long : 같은 소리 !vh',
    'one -> google : 소리',
    'long -> google : 소리 !hv',
    'google -> choose : 글자 후보',
    'long ~> stop-rule : 언제 끝낼까',
    'stop-rule ~> time-limit : 안 끝나면',
  ],
});
dia('choose', {
  rows: [
    'google first-wins command-pick answer',
    '.      interim    misheard     .',
  ],
  edges: [
    'google -> first-wins : 결과 2개',
    'first-wins -> command-pick : 후보 3개',
    'command-pick -> answer : 고른 말',
    'first-wins ~> interim : 확정 없으면',
    'command-pick ~> misheard : 먼저 고침',
  ],
});
dia('answer', {
  rows: [
    'choose status-line compare',
    '.      messages    results',
  ],
  edges: [
    'choose -> status-line : 알아들은 말',
    'choose ~> messages : 글자가 없으면 !vh',
    'status-line -> compare : 정답과 비교',
    'compare ~> results : 사람 목소리',
  ],
});
dia('results', {
  rows: [
    'agc     rate    long    quiet-media',
    'r-level r-noise r-pause r-video',
    'r-time  r-cost  r-words r-limits',
  ],
  edges: [
    'agc -> r-level : 키움',
    'rate -> r-noise : 그대로',
    'long -> r-pause : 이어 들음',
    'quiet-media -> r-video : 1/5로',
  ],
  groups: ['r-level r-noise r-pause r-video : 정확도', 'r-time r-cost r-words r-limits : 드는 것, 남은 것'],
  legend: { flow: '이 방법으로 나아짐' },
});
dia('dropped', {
  rows: [
    'd-comp    d-rise d-gain agc',
    'd-lowcut  d-ai   ns     .',
    'd-phrases .      .      command-pick',
  ],
  edges: [
    'd-comp -> d-rise : 다음에 시도',
    'd-rise -> d-gain : 줄이기만 하게',
    'd-gain -> agc : 더 가벼움',
    'd-phrases ~> command-pick : 대신 후보에서 고름',
  ],
  groups: ['d-comp d-rise d-gain : 소리를 키우는 방법', 'd-lowcut d-ai ns : 잡음을 빼는 방법'],
});
dia('browsers', {
  rows: [
    'b-chrome  track-check b-safari',
    'b-firefox .           b-iphone',
  ],
  edges: [
    'track-check -> b-chrome : 트랙을 받음',
    'track-check -> b-safari : 못 받음',
    'b-firefox ~> b-chrome : 여기서 열기',
    'b-safari ~> b-iphone : 조심할 것',
  ],
});
