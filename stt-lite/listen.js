/* stt-lite/listen.ts에서 만든 파일. 직접 고치지 않는다 */ // 마이크로 한 번 듣고 글자로 바꾼다. stt-lite/index.html과 voice-search-lite/index.html이 같이 쓴다.
// 이렇게 만든 이유와 측정값: README.md
export const SR = window.SpeechRecognition || window.webkitSpeechRecognition;

// 증폭은 브라우저 내장 자동 음량에 맡긴다. 잡음 제거는 켜면 더 틀려서 끈다. 에코 제거 대신 듣는 동안 영상 소리를 줄인다.
const MIC = { audio: { autoGainControl: true, noiseSuppression: false, echoCancellation: false } };

// 문장이 끝나는 말. 이어 듣기는 이걸로 끝나면 0.7초, 아니면 1.5초 동안 새 글자가 없을 때 끝낸다.
export const END = /(줘|주세요|돼요?|있어|없어|뭐야|나요|까요?|재생|멈춰|그만|도움말|앞으로|뒤로|켜기|끄기)$/;

// 후보 3개 가운데 명령과 딱 맞는 것이 있으면 1순위 대신 쓴다. 없으면 1순위를 그대로 둔다.
const COMMAND = /^(재생|멈춰|도움말|볼륨 ?(올려|내려) ?줘|\d+ ?초 ?(앞|뒤)으?로|((화면|음성|영상) ?)?(해설|자막) ?(켜 ?줘|꺼 ?줘|켜기|끄기|틀어 ?줘|보여 ?줘|숨겨 ?줘|그만))$/;
const MISHEARD                     = [[/거죠$/, '꺼 줘'], [/^차 ?막혀 ?줘$/, '자막 켜 줘'], [/해솔/, '해설'], [/^식초 ?(?=앞|뒤)/, '10초 ']];
export const pick = (alts          ) => alts.map(a => MISHEARD.reduce((s, [from, to]) => s.replace(from, to), a.trim())).find(s => COMMAND.test(s)) ?? alts[0].trim();

// 재생 중인 영상 소리를 1/5로 줄이고, 되돌리는 함수를 돌려준다. iOS는 소리 크기를 못 바꿔서 잠깐 멈춘다.
function quietMedia() {
  const undo = [...document.querySelectorAll                  ('video, audio')].filter(m => !m.paused).map(m => {
    const v = m.volume; m.volume = v / 5;
    if (v && m.volume === v) { m.pause(); return () => m.play(); }
    return () => { m.volume = v; };
  });
  return () => undo.forEach(f => f());
}

                                                             

// 인식기 하나를 돌린다. continuous=false는 말이 멎으면 브라우저가 끝내고, true는 새 글자가 없을 때 여기서 끝낸다.
function recognize(track                         , continuous         , onText                         = () => {}) {
  const rec = new SR (); // 인식기가 없는 브라우저는 부르는 화면이 먼저 막는다
  let wait                    , limit                    , alts                  = null, text = '', error = '';
  Object.assign(rec, { lang: 'ko-KR', interimResults: true, maxAlternatives: 3, continuous });
  const done = new Promise       (resolve => {
    rec.onend = () => { clearTimeout(wait); clearTimeout(limit); resolve({ text: alts ? pick(alts) : text, error }); }; // 확정 결과가 안 오면 마지막 중간 글자를 쓴다
  });
  rec.onerror = e => { error = e.error; };
  rec.onresult = e => {
    const results = [...e.results], now = results.map(r => r[0].transcript).join('').trim();
    alts = results.length === 1 && results[0].isFinal ? [...results[0]].map(a => a.transcript) : null;
    if (now.replaceAll(' ', '') === text.replaceAll(' ', '')) return;
    text = now; onText(text);
    if (continuous) { clearTimeout(wait); wait = setTimeout(() => rec.stop(), END.test(text) ? 700 : 1500); }
  };
  track ? rec.start(track) : rec.start();
  // 주변 말소리 때문에 글자가 계속 늘어도 15초면 끝낸다. iOS 27은 끝났다는 신호가 안 올 때가 있어 2초 더 기다리고 직접 끝낸다(WebKit 버그 321436).
  limit = setTimeout(() => { rec.stop(); setTimeout(rec.onend, 2000); }, 15000);
  return { done, heard: () => text, stop: () => rec.stop(), abort: () => rec.abort() };
}

const PLAIN = '브라우저 기본 방식(마이크 설정을 바꾸지 않음)';

// 한 번 듣는다. done은 { text, error, how }로 끝난다. onStart는 마이크가 열려 말해도 될 때 부른다. tuned=false는 비교용 브라우저 기본 방식.
export function listen({ tuned = true, onText, onStart = () => {} }                                                                             = {}) {
  let running                                 = [], stream                         , stopped = false;
  const hear = async ()                 => {
    try { running = [recognize(tuned ? {}                     : null, false, onText)]; } // 트랙을 못 받는 브라우저(Safari, 안드로이드)는 {}를 무시하고 기본 마이크로 바로 듣는다
    catch (e) { if (!(e instanceof TypeError)) throw e; }
    if (running[0]) { onStart(); return { ...await running[0].done, how: PLAIN }; }

    stream = await navigator.mediaDevices.getUserMedia(MIC);
    if (stopped) return { text: '', error: 'aborted' };
    const track = stream.getAudioTracks()[0], how = track.getSettings().autoGainControl ? '자동 음량을 켠 마이크 + 인식기 2개' : '인식기 2개(이 마이크는 자동 음량을 못 켬)';
    const [one, long] = running = [recognize(track, false), recognize(track, true, onText)];
    onStart();
    // 한 문장 인식이 먼저 끝난다. 문장이 끝난 말이면 바로 쓰고, 말하다 멈춘 것이면 이어 듣기를 기다린다.
    const first = one.done.then(r => END.test(r.text) || (r.text && !long.heard()) ? r : long.done);
    // 둘 다 들은 글자가 없으면 3초만 더 듣는다. 소리는 났는데 인식기가 글자를 못 낼 때 15초를 기다리지 않게.
    one.done.then(() => setTimeout(() => long.heard() || long.stop(), 3000));
    let r = await Promise.race([first, long.done]);
    if (!r.text) r = await one.done;
    one.abort(); long.abort();
    return { ...r, how };
  };
  const restore = tuned ? quietMedia() : () => {};
  const done                 = hear().catch(e => ({ text: '', error: e.name })).finally(() => { stream?.getTracks().forEach(t => t.stop()); restore(); });
  return { done, stop: () => { stopped = true; running.forEach(r => r.stop()); } };
}
