/* stt-lite/index.ts에서 만든 파일. 직접 고치지 않는다 */ import { END, SR, listen, pick } from './listen.js';

                                                                                                                                                                                           
const $ =                           (id   ) => document.getElementById(id)               ;
// ---------- 화면 ----------
const MESSAGE                         = {
  'no-speech': '말소리를 듣지 못했어요. 마이크에 가까이 대고 다시 말해 주세요.',
  'not-allowed': '마이크 권한이 꺼져 있어요. 주소창 왼쪽 아이콘에서 마이크를 허용해 주세요.',
  'audio-capture': '마이크를 찾지 못했어요.', aborted: '듣기를 취소했어요.', network: '인식 서버에 연결하지 못했어요. 인터넷을 확인해 주세요.',
};
Object.assign(MESSAGE, { NotAllowedError: MESSAGE['not-allowed'], NotFoundError: MESSAGE['audio-capture'] });

let current                                   = null;
async function talk(button                   , tuned         ) {
  if (current) { current.stop(); return; }
  $('status').textContent = $('heard').textContent = ''; button.setAttribute('aria-pressed', 'true');
  current = listen({ tuned, onText: t => { $('heard').textContent = t; } });
  const r = await current.done;
  current = null; button.setAttribute('aria-pressed', 'false');
  $('heard').textContent = r.text; $('how').textContent = r.how ?? '';
  $('status').textContent = r.text ? `알아들은 말: ${r.text}` : MESSAGE[r.error] ?? (r.error ? `오류: ${r.error}` : MESSAGE['no-speech']);
  return r;
}
$('talk').onclick = () => talk($('talk'), true);
$('file').onchange = () => { const f = $('file').files?.[0]; if (f) { $('player').src = URL.createObjectURL(f); $('player').hidden = false; $('player').play(); } };

// 글자 오류율은 ../stt-test.html과 같은 방식
const norm = (s        ) => (s || '').normalize('NFC').toLowerCase().replace(/[\s\p{P}\p{S}]/gu, '');
function lev(a                   , b                   ) {
  a = [...a]; b = [...b];
  let prev = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const cur = [i];
    for (let j = 1; j <= b.length; j++) cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    prev = cur;
  }
  return prev[b.length];
}
const cer = (ref        , hyp        ) => lev(norm(ref), norm(hyp)) / norm(ref).length;

const SENTENCES = ['재생', '멈춰', '10초 앞으로', '볼륨 올려 줘', '해설 켜 줘', '자막 꺼 줘', '저번에 봤던 거 틀어 줘', '요리 영상 찾아 줘', '김치찌개 만드는 법 알려 줘', '불 났을 때 대피하는 방법 찾아 줘', '지금 라이브 뭐 있어', '이 영상 제목이 뭐야'];
const TURNS = SENTENCES.flatMap((s, i)                      => i % 2 ? [[s, false], [s, true]] : [[s, true], [s, false]]);
const NAME                         = { true: '이 샘플', false: '브라우저 기본' }, log                           = { true: [], false: [] };
let turn = 0;
function draw() {
  $('sentence').textContent = turn < TURNS.length ? `“${TURNS[turn][0]}”` : '다 읽었어요.';
  $('read').textContent = turn < TURNS.length ? `읽기 (${turn + 1}/${TURNS.length}, ${NAME[String(TURNS[turn][1])]} 방식)` : '끝';
  $('read').disabled = turn >= TURNS.length;
  $('score').innerHTML = [true, false].map(k => { const v = log[String(k)]; return `<tr><th scope="row">${NAME[String(k)]}</th><td class="num">${v.length}</td><td class="num">${v.filter(x => !x).length}</td><td class="num">${v.length ? (100 * v.reduce((a, b) => a + b) / v.length).toFixed(1) + '%' : '-'}</td></tr>`; }).join('');
}
$('read').onclick = async () => {
  const [sentence, tuned] = TURNS[turn], r = await talk($('read'), tuned);
  if (!r || (r.error && r.error !== 'no-speech')) return; // 권한·연결 오류는 기록하지 않는다
  log[String(tuned)].push(cer(sentence, r.text)); turn++; draw();
};
draw();
const block = (why        ) => { $('talk').disabled = $('read').disabled = true; $('status').textContent = `${why} Chrome, Edge 또는 Safari에서 열어 주세요.`; };
if (!SR) block('이 브라우저는 음성 인식을 지원하지 않아요.');
// Firefox 162는 한국어 서버 인식이 없고, start()가 오류 없이 바로 끝난다. 그래서 미리 물어본다.
SR?.available?.({ langs: ['ko-KR'], processLocally: false }).then(s => { if (s === 'unavailable') block('이 브라우저는 한국어 서버 인식을 지원하지 않아요.'); });

// 자체 점검
console.assert(END.test('자막 꺼 줘') && END.test('10초 앞으로') && !END.test('요리 영상') && !END.test('강아지'), '문장 끝말');
console.assert(pick([' 식초 앞으로', '식초 앞']) === '10초 앞으로' && pick(['음성 해설 거죠']) === '음성 해설 꺼 줘', '명령 후보');
console.assert(pick(['식초 만드는 법 알려 줘', '식초 만드는 법 알려줘']) === '식초 만드는 법 알려 줘', '명령이 아니면 그대로');
console.assert(cer('10초 앞으로', '10초앞으로.') === 0 && cer('멈춰', '') === 1, '글자 오류율');
