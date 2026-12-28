// 버튼을 눌렀을 때 지나가는 길

c('stt', 'STT 최적화', '가벼운 음성 인식', {
  s: '버튼을 누르고 말하면, 자원을 적게 쓰면서 덜 틀리게 알아듣는 길.',
  d: `소리를 직접 계산하는 코드 없이 네 가지만 한다. [[agc|마이크의 자동 음량을 켜고]], [[pair|인식기 2개를 같이 돌리고]], [[quiet-media|듣는 동안 영상 소리를 줄이고]], [[command-pick|후보에서 명령을 고른다]].

같은 녹음 432개에서 정확히 알아들은 비율이 **62.0%에서 85.4%**로 올랐다. CPU는 코어 1개의 1.7%, 메모리는 7 MB, 보내는 데이터는 1초에 58 KB 늘었다([[r-cost]]).

합성 목소리로 잰 값이다. 사람 목소리로는 [[compare|비교하기]]에서 재야 한다.`,
});

c('start', '듣기 시작', 'listen()', {
  s: '버튼을 누르면 영상 소리를 줄이고, 이 브라우저에서 어떤 방식으로 들을지 정한다.',
  d: `순서는 [[quiet-media]] → [[track-check]] → [[permission]]이다. 마이크 트랙을 못 받는 브라우저는 마이크를 따로 열지 않고 [[basic-mode]]로 바로 듣는다.

듣는 중에 버튼을 다시 누르면 그때까지 들은 글자로 끝낸다. 이 코드는 «listen.ts»에 있고, 검색 테스트 화면(«voice-search-lite»)도 같이 쓴다.`,
  f: 'listen.ts:53',
});
c('quiet-media', '영상 소리 줄이기', 'quietMedia()', {
  s: '듣는 동안 재생 중인 영상 소리를 1/5로 줄이고, 끝나면 되돌린다.',
  d: `영상 소리가 목소리만큼 크면 36번 중 8번만 알아들었다. 1/5로 줄이면 28번이다([[r-video]]). 소리 크기만 바꾸는 일이라 자원을 더 쓰지 않는다.

아이폰은 웹 페이지가 소리 크기를 못 바꾼다. 바꿔 봐도 그대로면 잠깐 멈췄다가 다시 재생한다.`,
  f: 'listen.ts:17',
  code: String.raw`function quietMedia() {
  const undo = [...document.querySelectorAll<HTMLMediaElement>('video, audio')].filter(m => !m.paused).map(m => {
    const v = m.volume; m.volume = v / 5;
    if (v && m.volume === v) { m.pause(); return () => m.play(); }
    return () => { m.volume = v; };
  });
  return () => undo.forEach(f => f());
}`,
});
c('track-check', '트랙 지원 확인', "start({}) → TypeError", {
  s: '마이크를 열지 않고, 이 브라우저가 마이크 트랙을 받는지 알아낸다.',
  d: `일부러 틀린 값을 넣어 «rec.start({})»를 부른다. 트랙을 받는 브라우저(Chrome 135 이상)는 «TypeError»를 던진다. 못 받는 브라우저(Safari, 안드로이드 Chrome)는 값을 무시하고 그대로 듣기 시작한다.

브라우저 이름으로 나누지 않는다. 그래서 나중에 Safari가 트랙을 받게 되면 고칠 것 없이 새 방식으로 듣는다.`,
  f: 'listen.ts:56',
  code: String.raw`    try { running = [recognize(tuned ? {} as MediaStreamTrack : null, false, onText)]; }
    catch (e) { if (!(e instanceof TypeError)) throw e; }
    if (running[0]) { onStart(); return { ...await running[0].done, how: PLAIN }; }`,
});
c('permission', '마이크 권한', 'getUserMedia', {
  s: '권한을 받고, 정한 설정으로 마이크를 연다.',
  d: `[[mic|마이크 설정]]을 넣어 한 번만 연다. 듣기가 끝나면 마이크를 닫는다. 거부하면 주소창에서 마이크를 허용하라고 [[messages|안내]]한다.

마이크는 «localhost»나 «https» 주소에서만 열린다.`,
  f: 'listen.ts:60',
});
c('basic-mode', '기본 방식으로 듣기', '트랙을 못 받는 브라우저', {
  s: '마이크 설정과 인식기 2개 없이, 브라우저가 하던 대로 듣는다.',
  d: `[[quiet-media]]와 [[command-pick|명령 고르기]]는 이때도 그대로 한다.

Chrome 소스에 적힌 기본값은 16 kHz, 소리 처리 없음, 한 문장이다. 조용하면 36번 중 35번 알아들었지만, 말하다가 0.8초 쉬면 36번 모두 틀렸다. 샘플과 비교한 "기본 방식"이 이것이다.`,
  rel: 'b-safari one',
});

c('mic', '마이크 설정', 'getUserMedia 설정 3개', {
  s: '브라우저에 들어 있는 자동 음량만 켜고, 잡음 제거와 에코 제거는 끈다.',
  d: `소리를 직접 계산하는 코드가 없다. 오디오 처리와 페이지가 쓴 CPU는 코어 1개의 1.7%였다. 직접 계산한 [[d-gain]]은 3.8%였다.`,
  f: 'listen.ts:6',
  code: String.raw`const MIC = { audio: { autoGainControl: true, noiseSuppression: false, echoCancellation: false } };`,
});
c('agc', '자동 음량 켬', 'autoGainControl: true', {
  s: '작은 목소리를 브라우저가 알아서 키운다.',
  d: `마이크 최대치의 0.3%(−50 dB)로 작은 목소리를 한 문장 인식기에 넣었을 때, 자동 음량이 없으면 36번 중 15번, 켜면 24번 중 20번 알아들었다.

구글 문서는 자동 음량도 끄라고 한다. 재 보니 작은 목소리에서는 켜는 쪽이 나았다. Chrome 소스를 보면 자동 음량이 운영체제의 마이크 음량까지 바꿀 수 있다. 실제로 바뀌는지는 재지 않았다.`,
  rel: 'r-level d-rise',
});
c('rate', '48 kHz 그대로', '1초에 48,000번 잰 소리', {
  s: '마이크 소리를 줄이지 않고 보낸다. 선풍기 소리가 있을 때 더 잘 알아듣는다.',
  d: `선풍기 소리가 목소리와 같은 크기일 때 16 kHz로 보내면 36번 중 16번, 48 kHz로 보내면 28번 알아들었다. 다른 처리는 하지 않은 값이다.

대신 인식기 하나가 1초에 보내는 데이터가 17 KB에서 38 KB로 는다([[r-cost]]).`,
});
c('ns', '잡음 제거 끔', 'noiseSuppression: false', {
  s: '켜면 더 틀려서 끈다.',
  d: `48번 중 맞힌 횟수가 바람 소리 21 → 14, 선풍기 37 → 33, TV 말소리 33 → 31로 줄었다. 잡음과 함께 말소리의 일부도 깎이기 때문으로 보인다(짐작이고 확인하지 않음).

구글 문서도 잡음 제거를 모두 끄라고 한다. 더 센 방법은 [[d-ai]]에 적었다.`,
  rel: 'r-noise d-lowcut',
});
c('ec', '에코 제거 끔', 'echoCancellation: false', {
  s: '스피커에서 나온 소리를 빼 주는 기능. 효과를 재지 못해서 끄고, 대신 영상 소리를 줄인다.',
  d: `시험용 Chrome은 소리를 실제로 내지 않아서 뺄 소리가 없었다. 그래서 효과를 **재지 못했다**.

Chrome 141부터 있는 «echoCancellation: 'all'»은 컴퓨터에서 나는 소리를 모두 빼는 설정이다. 스크린 리더 소리에 도움이 될 수 있어서 실제 기기로 재 볼 만하다. 이어폰을 쓰면 생기지 않는 문제다.`,
  rel: 'r-limits',
});

c('pair', '인식기 2개', 'SpeechRecognition 2개', {
  s: '같은 마이크 소리를 빠른 인식기와 끊기지 않는 인식기에 함께 넣는다.',
  d: `[[one]]는 빨리 끝나지만 말하다 쉬면 잘린다. [[long]]는 쉬어도 이어 듣지만 늦게 끝난다. 둘을 같이 돌려서 빠르면서도 잘리지 않게 했다.

자동 음량을 켠 채 재면 한 문장만 쓸 때 70.1%, 이어 듣기만 쓸 때 81.9%, 둘 다 쓸 때 84.4%를 정확히 알아들었다(같은 녹음 288개).`,
  n: '인식기 2개',
  f: 'listen.ts:63',
  code: String.raw`    const [one, long] = running = [recognize(track, false), recognize(track, true, onText)];`,
});
c('one', '한 문장 인식기', 'continuous = false', {
  s: '말이 멎으면 브라우저가 바로 끝낸다. 결과가 먼저 나온다.',
  d: `Chrome 소스를 보면 말한 길이가 3초보다 짧으면 0.5초, 길면 1초 조용할 때 끝낸다.

그래서 말하다가 쉬면 앞부분만 남는다. 0.8초 쉰 말은 36번 모두 틀렸다([[r-pause]]).`,
});
c('long', '이어 듣기 인식기', 'continuous = true', {
  s: '말하다가 쉬어도 계속 듣는다. 언제 끝낼지는 샘플이 정한다.',
  d: `스스로 끝나지 않아서 [[stop-rule]]에 따라 «stop()»을 부른다. 말하는 동안 화면에 보이는 글자도 이 인식기에서 온다.

데이터를 아껴야 하면 이 인식기 하나만 써도 된다.`,
});
c('google', '구글 서버', 'Chrome이 소리를 보내는 곳', {
  s: '소리를 받아 글자 후보를 돌려준다.',
  d: `Chrome에서 말한 소리는 구글 서버로 간다. 인식기가 2개라 같은 소리가 두 번 간다. 키를 넣을 필요는 없다.

같은 녹음을 다시 보내도 결과가 달라질 때가 있다. TV 말소리 조건은 기본 방식으로 두 번 재서 36번 중 25번과 18번이었다. 그래서 36번 중 7번 이하의 차이는 나아졌다고 보지 않았다.`,
});
c('stop-rule', '말 끝 판단', '0.7초 · 1.5초', {
  s: '새 글자가 0.7초 없으면 끝낸다. 문장이 덜 끝난 말이면 1.5초 기다린다.',
  d: `"~해 줘", "재생", "켜기"처럼 문장이 끝나는 말이면 0.7초다. "요리 영상"처럼 이어질 수 있는 말이면 1.5초다. 끝나는 말의 목록은 같은 파일 9번 줄 «END»에 있다.

숫자는 재서 정했다. 쉬지 않고 말할 때 새 글자 사이는 길어야 0.7초였고, 말하다 0.8초 쉬면 길어야 1.44초였다.`,
  f: 'listen.ts:40',
  code: String.raw`    if (now.replaceAll(' ', '') === text.replaceAll(' ', '')) return;
    text = now; onText(text);
    if (continuous) { clearTimeout(wait); wait = setTimeout(() => rec.stop(), END.test(text) ? 700 : 1500); }`,
});
c('time-limit', '15초 제한', 'setTimeout 15000', {
  s: '주변 말소리 때문에 끝나지 않아도 15초면 멈춘다.',
  d: `TV 소리가 계속 들어오면 글자가 계속 늘어서 [[stop-rule]]만으로는 끝나지 않는다.

두 인식기가 모두 들은 글자가 없으면 15초까지 가지 않는다. [[one]]가 끝난 뒤 3초만 더 듣고 다시 말해 달라고 한다. 녹음 288개 가운데 그때까지 둘 다 빈손이던 16개는 끝까지 글자가 나오지 않았다.

[[b-iphone|아이폰 버그]]처럼 끝났다는 신호가 오지 않을 때도 있다. 그때는 2초 더 기다렸다가 직접 끝내고 다시 말해 달라고 안내한다.`,
  f: 'listen.ts:46',
  code: String.raw`  limit = setTimeout(() => { rec.stop(); setTimeout(rec.onend, 2000); }, 15000);`,
});

c('choose', '결과 고르기', '인식기 2개 → 말 하나', {
  s: '두 인식기의 결과에서 하나를 고르고, 잘못 들은 명령을 바로잡는다.',
  d: `먼저 [[first-wins|어느 인식기의 결과를 쓸지]] 정하고, 그 안의 후보 3개에서 [[command-pick|명령과 맞는 것]]을 찾는다.`,
});
c('first-wins', '어느 결과를 쓸까', 'Promise.race', {
  s: '한 문장 인식기가 문장 끝까지 들었으면 바로 쓰고, 아니면 이어 듣기를 기다린다.',
  d: `그래서 정확히 알아들은 말의 절반은 말이 끝나고 0.71초 안에 결과가 나왔다. 이어 듣기만 쓰면 1.07초다.

결과를 고르면 다른 인식기는 바로 끈다.`,
  f: 'listen.ts:66',
  code: String.raw`    const first = one.done.then(r => END.test(r.text) || (r.text && !long.heard()) ? r : long.done);
    // 둘 다 들은 글자가 없으면 3초만 더 듣는다. 소리는 났는데 인식기가 글자를 못 낼 때 15초를 기다리지 않게.
    one.done.then(() => setTimeout(() => long.heard() || long.stop(), 3000));
    let r = await Promise.race([first, long.done]);
    if (!r.text) r = await one.done;
    one.abort(); long.abort();`,
});
c('command-pick', '명령과 맞는 후보', '후보 3개 중에서', {
  s: '후보 3개 가운데 명령과 딱 맞는 것이 있으면 1순위 대신 쓴다.',
  d: `명령이 아니면 1순위를 그대로 둔다. 그래서 "식초 만드는 법 알려 줘" 같은 검색 말은 바뀌지 않는다.

글자가 나온 결과 5,680개에 적용해 보니 틀린 것 109개가 맞게 바뀌었고, 맞은 것이 틀리게 바뀐 적은 없었다. 같은 결과를 보고 만든 표라서 실제로는 이보다 덜 고쳐질 수 있다.`,
  f: 'listen.ts:14',
  code: String.raw`export const pick = (alts: string[]) => alts.map(a => MISHEARD.reduce((s, [from, to]) => s.replace(from, to), a.trim())).find(s => COMMAND.test(s)) ?? alts[0].trim();`,
});
c('misheard', '잘못 들은 말 고치기', 'MISHEARD', {
  s: '자주 잘못 들리는 말 4가지를 명령으로 되돌린다.',
  d: `- 거죠 → 꺼 줘
- 차 막혀 줘 → 자막 켜 줘
- 해솔 → 해설
- 식초 앞으로 → 10초 앞으로

고친 말이 [[command-pick|명령과 딱 맞을 때만]] 쓴다.`,
  f: 'listen.ts:13',
  code: String.raw`const MISHEARD: [RegExp, string][] = [[/거죠$/, '꺼 줘'], [/^차 ?막혀 ?줘$/, '자막 켜 줘'], [/해솔/, '해설'], [/^식초 ?(?=앞|뒤)/, '10초 ']];`,
});
c('interim', '중간 글자 쓰기', 'interimResults', {
  s: '확정 결과 없이 끝나면 마지막으로 보이던 글자를 쓴다.',
  d: `목소리가 작거나 잡음이 있으면 중간 글자만 나오고 확정 결과가 오지 않을 때가 있다. 버리지 않고 결과로 쓴다.`,
  f: 'listen.ts:34',
});

c('answer', '결과 알려 주기', '글자 + 스크린 리더', {
  s: '알아들은 말을 화면에 보여 주고 스크린 리더로 읽는다.',
  d: `못 알아들었으면 [[messages|무엇을 하면 되는지]]를 말한다. 줄였던 영상 소리는 이때 되돌아온다.`,
  f: 'index.ts:14',
});
c('status-line', '스크린 리더로 읽기', 'role="status"', {
  s: '듣기가 끝난 뒤 "알아들은 말: …" 한 줄만 읽는다.',
  d: `말하는 동안 바뀌는 글자는 화면에만 보인다. 그것까지 읽으면 스크린 리더 소리가 마이크로 들어간다.

버튼은 «aria-pressed»로 듣는 중인지 알려 준다.`,
  f: 'index.html:32',
  code: String.raw`<p id="status" role="status"></p>`,
});
c('messages', '실패했을 때 안내', 'MESSAGE', {
  s: '못 들은 까닭에 맞춰 무엇을 하면 되는지 말해 준다.',
  d: `- 말소리 없음: 마이크에 가까이 대고 다시 말하기
- 권한 꺼짐: 주소창에서 마이크 허용하기
- 마이크 없음, 서버 연결 실패, 듣기 취소

아무 말도 하지 않으면 9초 안에 안내가 나왔다.`,
  f: 'index.ts:6',
});
c('compare', '내 목소리로 비교하기', '문장 12개 × 2번', {
  s: '문장 12개를 두 번씩 읽어 샘플과 기본 방식의 글자 오류율을 나란히 본다.',
  d: `사람 목소리로 잰 값이 아직 없다. 그 값을 채우는 곳이다. 어느 방식을 먼저 읽을지는 문장마다 바뀐다.

글자 오류율은 «stt-test.html»과 같은 방식으로 센다.`,
  f: 'index.ts:41',
  rel: 'r-limits',
});
