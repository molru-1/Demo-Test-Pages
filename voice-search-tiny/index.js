/* voice-search-tiny/index.ts에서 만든 파일. 직접 고치지 않는다 */ import { SR, listen } from '../stt-lite/listen.js';

                                                                                                         
const $ =                        (id        ) => document.getElementById(id)     ;
const box = $                  ('q'), mic = $                   ('mic');
const say = (text        ) => { $('status').textContent = text; };
let latest = 0;

async function search(text        ) {
  box.value = text;
  if (!text.trim()) return say('찾을 말을 넣어 주세요.');
  const mine = ++latest;
  try {
    const answer = await fetch('/api/search?q=' + encodeURIComponent(text));
    if (!answer.ok) throw new Error();
    const reply        = await answer.json();
    if (mine !== latest) return;  // 늦게 온 앞 검색은 버린다
    $('results').replaceChildren(...reply.results.map(v => Object.assign(document.createElement('li'), { textContent: `${v.title} · ${v.channel}` })));
    $('how').textContent = `찾은 방법: ${reply.by} · 서버에서 ${reply.ms}ms`;
    say(reply.results.length ? `"${text}" 결과 ${reply.results.length}개. 1번: ${reply.results[0].title}` : `"${text}" 영상을 찾지 못했어요. 다른 말로 찾아 보세요.`);
  } catch { if (mine === latest) say('검색 서버에 연결하지 못했어요.'); }
}

$('form').addEventListener('submit', e => { e.preventDefault(); search(box.value); });
$('samples').append(...['짐장 김치 담구는 법', '저태계 비밀 이십일 회', '눈 오는날 바람소리', '바다 보면서 커피 마시는 곳', '스트래칭'].map(text => {
  const button = Object.assign(document.createElement('button'), { type: 'button', textContent: text });
  button.addEventListener('click', () => search(text));
  return button;
}));

let hearing                                       ;
if (!SR) mic.hidden = true;  // 음성 인식이 없는 브라우저
mic.addEventListener('click', async () => {
  if (hearing) return hearing.stop();
  hearing = listen({ onStart: () => { mic.textContent = '그만 듣기'; say('말씀하세요.'); }, onText: text => { box.value = text; } });
  const { text, error } = await hearing.done;
  hearing = undefined; mic.textContent = '말하기';
  if (text) return search(text);
  say(error === 'not-allowed' || error === 'NotAllowedError' ? '마이크를 쓸 수 없어요. 브라우저 설정에서 허용해 주세요.' : '못 들었어요. 다시 말씀해 주세요.');
});
