/* stt-test.ts에서 만든 파일. 직접 고치지 않는다 */                                                  

                                                                                                                                       
                                                                                                                                             
                                                                                                                 
                                                                                                              
                                                                 
const $ =                           (id   ) => document.getElementById(id)               ;

// ---------- 정확도 ----------
const norm = (s        ) => (s || '').normalize('NFC').toLowerCase().replace(/[\s\p{P}\p{S}]/gu, '');
function lev(a                   , b                   ) {
  a = [...a]; b = [...b];
  let prev = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const cur = [i];
    for (let j = 1; j <= b.length; j++) {
      cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    }
    prev = cur;
  }
  return prev[b.length];
}
function cer(ref        , hyp        ) {
  const r = norm(ref);
  return r ? lev(r, norm(hyp)) / r.length : null;
}
// 자체 점검
console.assert(cer('10초 앞으로', '10초앞으로.') === 0, 'CER: 띄어쓰기·문장부호 무시');
console.assert(Math.abs(cer('재생해', '재생헤')  - 1 / 3) < 1e-9, 'CER: 한 글자 틀림');
console.assert(cer('멈춰', '') === 1, 'CER: 빈 결과');
console.assert(cer('', '아무말') === null, 'CER: 정답 없음');

// ---------- 환경 ----------
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
const HAS_LOCAL = !!SR && 'processLocally' in SR.prototype && typeof SR.available === 'function';
const browser = (() => {
  const u = navigator.userAgent;
  if (/Edg\//.test(u)) return 'Edge';
  if (/Firefox\/|FxiOS/.test(u)) return 'Firefox';
  if (/iPhone|iPad/.test(u)) return 'iOS(WebKit)';
  if (/Chrome\//.test(u)) return /Android/.test(u) ? 'Chrome(Android)' : 'Chrome';
  if (/Safari\//.test(u)) return 'Safari';
  return '기타';
})();
const hasWebGPU = async () => !!(navigator.gpu && await navigator.gpu.requestAdapter().catch(() => null));

(async () => {
  const items                              = [
    ['브라우저', browser],
    ['보안 컨텍스트(마이크 가능)', isSecureContext ? '예' : '아니요: localhost나 https로 열어 주세요'],
    ['Web Speech API', !SR ? '지원 안 함' : window.SpeechRecognition ? '지원 (SpeechRecognition)' : '지원 (webkitSpeechRecognition)'],
    ['기기 안 인식(processLocally)', HAS_LOCAL ? '지원' : '지원 안 함'],
    ['WebGPU', (await hasWebGPU()) ? '사용 가능' : '없음 (Whisper는 WASM으로 실행)'],
    ['CPU 코어', navigator.hardwareConcurrency ?? '알 수 없음'],
    ['메모리', navigator.deviceMemory ? `약 ${navigator.deviceMemory}GB (브라우저가 대략값만 알려 줌)` : '알 수 없음'],
  ];
  $('env').replaceChildren(...items.flatMap(([k, v]) => {
    const dt = document.createElement('dt'); dt.textContent = k;
    const dd = document.createElement('dd'); dd.textContent = String(v);
    return [dt, dd];
  }));
})();
if (!SR) {
  // Firefox 160 미만·Firefox 안드로이드 등: 내장 음성 인식이 없으니 Whisper로 바로 테스트할 수 있게 켜 둠
  $('ws-on').checked = false; $('ws-on').disabled = true;
  $('wh-on').checked = true;
  $('ws-hint').textContent = '이 브라우저는 Web Speech 음성 인식을 지원하지 않아요(예: Firefox 160 미만, Firefox 안드로이드). 아래 Whisper를 켜 두었으니 "모델 불러오기"를 누른 뒤 녹음하세요.';
  $('status').textContent = '이 브라우저는 Web Speech를 지원하지 않아요. Whisper 모델을 불러온 뒤 녹음하세요.';
}
if (!HAS_LOCAL) {
  $('ws-local').disabled = true; $('ws-local-check').disabled = true;
  $('ws-local-status').textContent = '이 브라우저는 기기 안 인식(processLocally)을 지원하지 않아요. Chrome 139+나 Firefox 160+에서 돼요.';
}
// available(): available | downloadable | downloading | unavailable
$('ws-local-check').onclick = async () => {
  const langs = [$('ws-lang').value || 'ko-KR'];
  const st = $('ws-local-status');
  try {
    let a = await SR .available ({ langs, processLocally: true });
    if (a === 'downloadable' && confirm(`${langs[0]} 기기 안 인식 언어 팩을 내려받을까요?`)) {
      st.textContent = '언어 팩 설치 중…';
      const ok = await SR .install ({ langs, processLocally: true });
      a = ok ? await SR .available ({ langs, processLocally: true }) : '설치 실패';
    }
    const msg = ({ available: '사용 가능해요', downloadable: '내려받아야 해요', downloading: '내려받는 중이에요', unavailable: '이 언어는 기기 안 인식을 지원하지 않아요' }                          )[a] ?? a;
    st.textContent = `${langs[0]} 기기 안 인식: ${msg}`;
  } catch (e) { st.textContent = `확인 실패: ${(e         ).message}`; }
};

// ---------- 정답 문장 ----------
const DEFAULT_REFS = [
  // 기획 초안·와이어프레임 v0.7의 음성 명령(재생·정지·탐색·볼륨·해설)과 음성 검색 예시
  '재생', '멈춰', '10초 앞으로', '10초 뒤로', '볼륨 올려 줘', '볼륨 내려 줘', '해설 켜 줘', '해설 꺼 줘',
  '집밥연구소 김장 영상 틀어줘', '저번에 봤던 거 틀어줘', '바다 소리 검색해 줘', '요리 영상 찾아 줘',
  '첫 번째 거 틀어줘', '지금 라이브 뭐 있어', '도움말',
];
$('refs').value = localStorage.getItem('stt-test-refs') ?? DEFAULT_REFS.join('\n');
let refIdx = 0;
const refList = () => $('refs').value.split('\n').map(s => s.trim()).filter(Boolean);
function showRef() {
  const list = refList();
  refIdx = Math.min(refIdx, Math.max(list.length - 1, 0));
  $('ref-now').textContent = list[refIdx] ?? '(문장이 없어요)';
  $('ref-pos').textContent = `${list.length ? refIdx + 1 : 0} / ${list.length}`;
}
$('refs').addEventListener('input', () => { localStorage.setItem('stt-test-refs', $('refs').value); showRef(); });
$('prev').onclick = () => { refIdx = Math.max(0, refIdx - 1); showRef(); };
$('next').onclick = () => { refIdx = Math.min(refList().length - 1, refIdx + 1); showRef(); };
showRef();

const say = (msg        ) => { $('status').textContent = msg; };

// ---------- 기록 ----------
               
                                                                  
                                                                                                                  
                                                              
                                                                                     
 
const rows        = JSON.parse(localStorage.getItem('stt-test-rows') || '[]');
const save = () => localStorage.setItem('stt-test-rows', JSON.stringify(rows));
const fmt = (v                           , d = 0) => (v == null || Number.isNaN(v)) ? '' : v.toFixed(d);
const pct = (v                           ) => v == null ? '' : `${(v * 100).toFixed(1)}%`;

function addRow(r     ) {
  r.id = rows.length + 1;
  r.time = new Date().toISOString();
  r.browser = browser;
  r.note ??= $('note').value;
  if (!r.error) {
    r.cer = cer(r.ref, r.hyp);
    r.exact = norm(r.ref) === norm(r.hyp);
    r.rtf = r.proc != null && r.dur ? r.proc / (r.dur * 1000) : null; // proc는 ms, dur는 초
  }
  rows.push(r); save(); renderRow(r); renderSummary();
  say(r.error ? `${r.engine}: 오류 (${r.error})` : `${r.engine}: "${r.hyp}" · CER ${pct(r.cer)} · 지연 ${fmt(r.latency)}ms`);
}

function renderRow(r     ) {
  const tr = document.createElement('tr');
  const cells = [
    r.id, r.engine, r.ref, r.error ? `오류: ${r.error}` : r.hyp,
    pct(r.cer), pct(r.bestCer), r.error ? '' : (r.exact ? '일치' : '다름'),
    fmt(r.latency), fmt(r.first), fmt(r.proc), fmt(r.rtf, 2), fmt(r.dur, 1),
  ];
  cells.forEach((v, i) => {
    const td = document.createElement('td');
    td.textContent = String(v ?? '');
    if (i >= 4 && i !== 6) td.className = 'num';
    if (i === 6 && r.exact) td.className = 'ok';
    if (i === 3 && r.error) td.className = 'err';
    tr.append(td);
  });
  $('log').tBodies[0].prepend(tr);
}

const mean = (a          ) => a.length ? a.reduce((s, x) => s + x, 0) / a.length : null;
const median = (a          ) => { if (!a.length) return null; const s = [...a].sort((x, y) => x - y); const m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
function renderSummary() {
  const groups = new Map               ();
  for (const r of rows) {
    const key = `${r.engine} · ${r.browser}`;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key) .push(r);
  }
  const body = $('sum').tBodies[0];
  body.replaceChildren();
  for (const [key, list] of groups) {
    const ok = list.filter(r => !r.error);
    const lat = ok.map(r => r.latency).filter(v => v != null);
    const rtf = ok.map(r => r.rtf).filter(v => v != null);
    const tr = document.createElement('tr');
    [key, ok.length, pct(mean(ok.map(r => r.cer).filter(v => v != null))),
     ok.length ? pct(ok.filter(r => r.exact).length / ok.length) : '',
     fmt(mean(lat)), fmt(median(lat)), fmt(mean(rtf), 2), list.length - ok.length,
    ].forEach((v, i) => { const td = document.createElement(i ? 'td' : 'th'); if (!i) td.scope = 'row'; else td.className = 'num'; td.textContent = String(v ?? ''); tr.append(td); });
    body.append(tr);
  }
}
rows.forEach(renderRow); renderSummary();

$('clear').onclick = () => {
  if (!confirm('기록을 모두 지울까요? 되돌릴 수 없어요. 필요하면 먼저 CSV로 내보내세요.')) return;
  rows.length = 0; save(); $('log').tBodies[0].replaceChildren(); renderSummary(); say('기록을 지웠어요.');
};
$('csv').onclick = () => {
  const cols = ['id', 'time', 'browser', 'note', 'engine', 'ref', 'hyp', 'cer', 'bestCer', 'exact', 'latency', 'first', 'proc', 'rtf', 'dur', 'error']         ;
  const esc = (v         ) => v == null ? '' : `"${String(v).replace(/"/g, '""')}"`;
  const csv = '\uFEFF' + [cols.join(','), ...rows.map(r => cols.map(c => esc(r[c])).join(','))].join('\n');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
  a.download = `stt-test-${browser}-${new Date().toISOString().slice(0, 16).replace(/[:T]/g, '')}.csv`;
  a.click(); URL.revokeObjectURL(a.href);
};

// ---------- Whisper (transformers.js) ----------
// transformers.js에서 쓰는 부분만 적은 타입
                                                                                                               
                        
                                                                                                                                                                         
 
let tf                      = null, wh                                          = null;
for (const id of ['wh-model', 'wh-device', 'wh-dtype']         ) {
  $(id).addEventListener('change', () => { if (wh) { wh = null; $('wh-status').textContent = '설정이 바뀌었어요. 모델을 다시 불러와 주세요.'; } });
}
$('wh-load').onclick = async () => {
  const btn = $('wh-load'); btn.disabled = true;
  try {
    const model = $('wh-model').value;
    let device = $('wh-device').value;
    if (device === 'auto') device = (await hasWebGPU()) ? 'webgpu' : 'wasm';
    let dtype                                  = $('wh-dtype').value;
    // WebGPU는 인코더 fp32 + 디코더 q4 조합이 transformers.js Whisper 예제의 기본값
    if (dtype === 'auto') dtype = device === 'webgpu' ? { encoder_model: 'fp32', decoder_model_merged: 'q4' } : 'q8';
    const status = $('wh-status');
    status.textContent = '라이브러리 불러오는 중…';
    // shortcut: CDN에서 3.x 최신을 받음, 결과가 버전마다 달라지면 버전을 고정할 것
    tf ??= await import('https://cdn.jsdelivr.net/npm/@huggingface/transformers@3');
    const t0 = performance.now();
    const pipe = await tf .pipeline('automatic-speech-recognition', model, {
      device, dtype,
      progress_callback: p => { if (p.status === 'progress') status.textContent = `내려받는 중: ${p.file} ${Math.round(p.progress)}%`; },
    });
    status.textContent = '워밍업 중…';
    await pipe(new Float32Array(16000), { language: 'korean', task: 'transcribe' });
    const loadS = (performance.now() - t0) / 1000;
    const dtypeName = typeof dtype === 'string' ? dtype : 'fp32+q4';
    wh = { pipe, label: `Whisper ${model.split('whisper-')[1]} (${device}, ${dtypeName})` };
    status.textContent = `준비됨: ${wh.label}. 불러오기+워밍업 ${loadS.toFixed(1)}초`;
    say(`Whisper 준비됨 (${loadS.toFixed(1)}초)`);
  } catch (e) {
    wh = null;
    $('wh-status').textContent = `불러오기 실패: ${(e         ).message}`;
    say('Whisper 불러오기 실패');
  } finally { btn.disabled = false; }
};

async function toMono16k(blob      ) {
  const Ctx = window.AudioContext || window.webkitAudioContext;
  const ctx = new Ctx({ sampleRate: 16000 }); // decodeAudioData가 16kHz로 리샘플
  try {
    const ab = await ctx.decodeAudioData(await blob.arrayBuffer());
    return { data: ab.getChannelData(0), duration: ab.duration };
  } finally { ctx.close(); }
}

                                                    
async function runWhisper(audio           , ref        , tStart        ) {
  const label = wh?.label ?? 'Whisper';
  try {
    if (!wh) throw new Error('모델을 먼저 불러오세요');
    const { data, duration } = await audio();
    const t1 = performance.now();
    const out = await wh.pipe(data, { language: 'korean', task: 'transcribe' });
    const t2 = performance.now();
    addRow({ engine: label, ref, hyp: (out.text || '').trim(), latency: t2 - tStart, proc: t2 - t1, dur: duration });
  } catch (e) { addRow({ engine: label, ref, hyp: '', error: (e         ).message }); }
}

// ---------- 서버 STT ----------
async function runServer(blob      , ref        , tStart        , audio           ) {
  const url = $('sv-url').value.trim();
  const model = $('sv-model').value.trim();
  const label = `서버 ${model}`.trim();
  try {
    if (!url) throw new Error('서버 주소가 없어요');
    const ext = blob.type.includes('mp4') ? 'mp4' : blob.type.includes('ogg') ? 'ogg' : 'webm';
    const fd = new FormData();
    fd.append('file', blob, `audio.${ext}`);
    if (model) fd.append('model', model);
    fd.append('language', 'ko');
    fd.append('response_format', 'json');
    const res = await fetch(url, { method: 'POST', body: fd });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const json                    = await res.json();
    const t2 = performance.now();
    const dur = await audio().then(a => a.duration, () => null);
    addRow({ engine: label, ref, hyp: (json.text || '').trim(), latency: t2 - tStart, dur });
  } catch (e) { addRow({ engine: label, ref, hyp: '', error: (e         ).message }); }
}

function runFileEngines(blob      , ref        , tStart        ) {
  let audioP                               = null;
  const audio = () => (audioP ??= toMono16k(blob));
  const jobs = [];
  if ($('wh-on').checked) jobs.push(runWhisper(audio, ref, tStart));
  if ($('sv-on').checked) jobs.push(runServer(blob, ref, tStart, audio));
  return jobs;
}

// ---------- Web Speech ----------
                  
                                                                                                          
                                                                
 
function startWebSpeech(t0        ) {
  const st = { finals: [], interim: '', tFirst: null, tFinal: null, error: null }                     ; // 나머지는 아래에서 채운다
  const rec = new SR ();
  rec.lang = $('ws-lang').value || 'ko-KR';
  rec.continuous = true;
  rec.interimResults = true;
  rec.maxAlternatives = Math.max(1, +$('ws-alts').value || 1);
  st.local = HAS_LOCAL && $('ws-local').checked;
  if (st.local) rec.processLocally = true; // 서버로 보내지 않고 기기 안에서만 인식
  st.rec = rec;
  rec.onresult = e => {
    const now = performance.now();
    if (st.tFirst === null) st.tFirst = now - t0;
    // 매번 전체 결과로 다시 만듦: Safari는 continuous에서 결과를 다시 보내기도 해서
    const finals             = [];
    let interim = '';
    for (let i = 0; i < e.results.length; i++) {
      const r = e.results[i];
      if (r.isFinal) finals.push(Array.from({ length: r.length }, (_, k) => r[k].transcript.trim()));
      else interim += r[0].transcript;
    }
    if (finals.length !== st.finals.length) st.tFinal = now;
    st.finals = finals; st.interim = interim;
    $('interim').textContent = [...finals.map(f => f[0]), interim].join(' ');
  };
  rec.onerror = e => { st.error = e.error; };
  st.done = new Promise(res => { rec.onend = () => res(st); });
  try { rec.start(); } catch (e) { st.error = (e         ).message; rec.onend(); }
  return st;
}

function webSpeechRow(st        , ref        , tStop        , dur        ) {
  const engine = `Web Speech (${$('ws-lang').value || 'ko-KR'}${st.local ? ', 기기 안' : ''})`;
  const text = st.finals.map(f => f[0]).join(' ').trim();
  const hyp = text || st.interim.trim();
  if (!hyp) return addRow({ engine, ref, hyp: '', error: st.error || '인식 결과 없음' });
  const latency = st.tFinal != null ? Math.max(0, st.tFinal - tStop) : performance.now() - tStop;
  const bestCer = st.finals.length === 1 ? Math.min(...st.finals[0].map(a => cer(ref, a) )) : null;
  addRow({ engine, ref, hyp, bestCer, latency, first: st.tFirst, dur, ...(text ? {} : { note: `${$('note').value} [최종 없음, 중간 결과 사용]` }) });
}

// ---------- 녹음 ----------
                                                                                                                                  
let stream                     = null, session                 = null, lastAudio                                     = null, busy = false;
async function getStream() {
  stream ??= await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  return stream;
}
function setRecUI(recording         ) {
  const b = $('rec');
  b.setAttribute('aria-pressed', String(recording));
  b.textContent = recording ? '녹음 끝 (측정)' : '녹음 시작';
}

async function startRec() {
  const ref = refList()[refIdx];
  if (!ref) return say('정답 문장을 먼저 적어 주세요.');
  if (!$('ws-on').checked && !$('wh-on').checked && !$('sv-on').checked) return say('엔진을 하나 이상 고르세요.');
  if ($('wh-on').checked && !wh) return say('Whisper 모델을 먼저 불러오세요.');
  let s;
  try { s = await getStream(); }
  catch (e) { return say((e         ).name === 'NotAllowedError' ? '마이크 권한이 거부됐어요. 주소창 왼쪽 자물쇠에서 마이크를 허용해 주세요. Claude 앱 안 브라우저는 마이크를 막으니 Chrome이나 Safari로 여세요.' : `마이크를 열 수 없어요: ${(e         ).message}`); }
  const recorder = new MediaRecorder(s);
  const chunks         = [];
  recorder.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
  const recDone = new Promise       (res => { recorder.onstop = res; });
  const t0 = performance.now();
  recorder.start();
  session = { ref, recorder, chunks, recDone, t0, ws: $('ws-on').checked ? startWebSpeech(t0) : null };
  $('interim').textContent = '';
  setRecUI(true);
  say(`듣는 중: "${ref}"를 말한 뒤 녹음 끝을 누르세요.`);
}

async function stopRec() {
  const sess = session ; session = null;
  const tStop = performance.now();
  sess.recorder.stop();
  sess.ws?.rec.stop();
  setRecUI(false);
  busy = true; $('rec').disabled = true; $('rerun').disabled = true;
  say('측정 중…');
  try {
    await sess.recDone;
    const blob = new Blob(sess.chunks, { type: sess.recorder.mimeType });
    const dur = (tStop - sess.t0) / 1000;
    lastAudio = { blob, ref: sess.ref };
    const a = $('dl-audio');
    if (a.href) URL.revokeObjectURL(a.href);
    a.href = URL.createObjectURL(blob);
    a.download = `rec-${Date.now()}.${blob.type.includes('mp4') ? 'mp4' : 'webm'}`;
    a.hidden = false;
    const jobs = runFileEngines(blob, sess.ref, tStop);
    if (sess.ws) jobs.push(sess.ws.done.then(st => webSpeechRow(st, sess.ref, tStop, dur)));
    await Promise.all(jobs);
    if ($('auto-next').checked && refIdx < refList().length - 1) { refIdx++; showRef(); }
  } finally {
    busy = false; $('rec').disabled = false; $('rerun').disabled = !lastAudio;
  }
}

$('rec').onclick = () => { if (busy) return; session ? stopRec() : startRec(); };
$('rerun').onclick = async () => {
  if (!lastAudio || busy) return;
  if (!$('wh-on').checked && !$('sv-on').checked) return say('Whisper나 서버를 하나 이상 고르세요.');
  if ($('wh-on').checked && !wh) return say('Whisper 모델을 먼저 불러오세요.');
  busy = true; $('rec').disabled = true; $('rerun').disabled = true;
  say('다시 돌리는 중…');
  try { await Promise.all(runFileEngines(lastAudio.blob, lastAudio.ref, performance.now())); }
  finally { busy = false; $('rec').disabled = false; $('rerun').disabled = false; }
};
