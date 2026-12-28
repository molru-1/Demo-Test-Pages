/* voice-search/index.ts에서 만든 파일. 직접 고치지 않는다 */                                                                                            

                                                                                                                                     
                                                                                                       
                                                                                                        
const $ =                           (id   ) => document.getElementById(id)               ;
const input = (selector        ) => document.querySelector                  (selector) ;
const say = (msg        ) => { $('status').textContent = msg; };
const CHECKS = [
  ['집밥연구소 김장 영상 틀어줘', 'v1'],
  ['저택의 비밀 21회 찾아 줘', 'v4'],
  ['바다 소리 들려줘', 'v3'],
];

async function api   (path        , opts              )             {
  const r = await fetch(path, opts);
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(body.detail ? (typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)) : `HTTP ${r.status}`);
  return body;
}

async function search(q        , how        , sttMs                  = '') {
  q = q.trim();
  if (!q) return say('검색어가 비어 있어요.');
  const t0 = performance.now();
  try {
    const res = await api             ('/api/search', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(searchBody(q)) });
    const rt = Math.round(performance.now() - t0);
    const list = $('results'); list.replaceChildren();
    for (const h of res.results) {
      const li = document.createElement('li');
      const st = res.info ? ` · BM25 ${res.info.bm25_ranks[h.video_id] ?? '-'}위 · 벡터 ${res.info.vector_ranks[h.video_id] ?? '-'}위` : '';
      li.textContent = `${h.title} · ${h.channel} (${h.video_id}, 점수 ${h.score}${st})`;
      list.append(li);
    }
    const i = res.info;
    $('meta').textContent = `[${res.backend}${i ? ` · ${i.mode}${i.reranked ? ' + 리랭커' : ''}` : ''}] 검색어 조각: ${res.tokens.join(', ') || '(없음)'} · 서버 ${res.took_ms}ms`
      + (i ? ` (BM25 ${i.bm25_ms} · 벡터 ${i.vector_ms} · 리랭크 ${i.rerank_ms})` : '') + ` · 왕복 ${rt}ms`;
    // 와이어프레임 v0.7 낭독기 문장
    say(res.results.length ? `${how === '글자' ? '' : '음성으로 검색함. '}"${q}" 검색 결과 ${res.results.length}개입니다. 1위: ${res.results[0].title}` : '찾지 못했습니다. 다른 말로 다시 말씀해 주세요.');
    addLog(how, q, sttMs, `${res.took_ms} / ${rt}`, res.results[0]?.video_id ?? '-');
    return res;
  } catch (e) { say(`검색 실패: ${(e         ).message}`); }
}

function addLog(...cells                     ) {
  const tr = document.createElement('tr');
  for (const c of cells) { const td = document.createElement('td'); td.textContent = String(c); tr.append(td); }
  $('log').prepend(tr);
}

const CMD_KO                         = { play: '재생', pause: '멈춤', seek: '이동', volume: '볼륨', mute: '음소거', description: '음성 해설', subtitle: '자막',
  fullscreen: '전체 화면', speed: '속도', select: '결과 고르기', next: '다음 영상', prev: '이전 영상', read_results: '결과 읽기', help: '도움말' };
function showIntent(it        ) {
  const rows = [
    ['판단', { command: '명령', search: '검색', mixed: '명령 + 검색', unknown: '모름' }[it.type] + ` (${it.engine === 'llm' ? 'LLM' : '규칙'}, ${it.took_ms}ms)`],
    ['명령', it.commands.length ? it.commands.map(c => `${CMD_KO[c.name] ?? c.name} ${JSON.stringify(c.args) === '{}' ? '' : JSON.stringify(c.args)}`).join(' → ') : '-'],
    ['검색', it.search ? `"${it.search.query || '(없음)'}" · ${it.search.inferable ? '유추 가능' : '유추 불가'} · 방법 ${({ search: '바로 검색', history: '시청 기록', llm: 'LLM' })[it.search.strategy]} · 다음 ${it.search.then === 'play' ? '1위 재생' : '목록 읽기'}`
      + (Object.keys(it.search.slots).length ? ` · ${JSON.stringify(it.search.slots)}` : '') : '-'],
    ['LLM 필요', it.needs_llm ? `예 (${it.reason})` + (it.llm_enabled ? '' : ' · LLM 꺼짐') + (it.llm_error ? ` · 오류 ${it.llm_error}` : '') : `아니요 (${it.reason})`],
    ['알림 문장', it.say],
  ];
  const dl = $('intent'); dl.replaceChildren();
  for (const [k, v] of rows) { const dt = document.createElement('dt'); dt.textContent = k; dt.style.fontWeight = '600'; const dd = document.createElement('dd'); dd.textContent = v; dl.append(dt, dd); }
}

async function handle(text        , how        , sttMs                  = '') {
  if (!$('intent-on').checked) return search(text, how, sttMs);
  let it;
  try { it = await api        ('/api/intent', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) }); }
  catch (e) { return say(`판단 실패: ${(e         ).message}`); }
  showIntent(it);
  if (it.search && it.search.strategy === 'search' && it.search.query) {
    const res = await search(it.search.query, how, sttMs);
    if (res && it.commands.length) say(`${it.say} ${$('status').textContent}`);
  } else {
    $('results').replaceChildren(); $('meta').textContent = '검색하지 않음(명령이거나, 무엇을 찾는지 더 알아야 함)';
    say(it.say + (it.search && it.search.strategy === 'history' ? ' (시청 기록은 아직 없어요: 혜성 님 12/25 작업)' : ''));
  }
}

$('text-form').onsubmit = e => { e.preventDefault(); handle($('q').value, '글자'); };

// ---------- 말로 찾기 ----------
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
let rec                           = null, recorder                       = null, stream                     = null, chunks         = [], stopAt = 0;
const searchBody = (q        ) => ({ q, k: 5, mode: $('mode-sel').value, rerank: $('rerank').checked });
const mode = () => input('input[name=mode]:checked').value;
const setPressed = (on         ) => { $('mic').setAttribute('aria-pressed', String(on)); $('mic').textContent = on ? '그만 듣기' : '말로 찾기'; };

$('mic').onclick = async () => {
  if ($('mic').getAttribute('aria-pressed') === 'true') {   // 두 번째 클릭: 끝
    stopAt = performance.now();
    if (rec) rec.stop();
    if (recorder && recorder.state === 'recording') recorder.stop();
    return;
  }
  $('heard').textContent = '-'; $('interim').textContent = '';
  if (mode() === 'web') startWebSpeech(); else startRecording();
};

function startWebSpeech() {
  if (!SR) return say('이 브라우저는 Web Speech 음성 인식을 지원하지 않아요. 서버 STT를 고르거나 글자로 찾으세요.');
  rec = new SR(); rec.lang = 'ko-KR'; rec.interimResults = true; rec.continuous = false;
  let finalText = '';
  rec.onresult = e => {
    let interim = '';
    for (const r of e.results) (r.isFinal ? (finalText = r[0].transcript) : (interim += r[0].transcript));
    $('interim').textContent = interim;
  };
  rec.onerror = e => say(e.error === 'not-allowed' ? '마이크를 쓸 수 없어요. 주소창에서 마이크를 허용하거나 글자로 찾으세요.' : e.error === 'no-speech' ? '잘 듣지 못했습니다. 다시 말씀해 주세요.' : `음성 인식 오류: ${e.error}`);
  rec.onend = () => {
    setPressed(false); rec = null;
    const sttMs = stopAt ? Math.round(performance.now() - stopAt) : 0; stopAt = 0;
    $('heard').textContent = finalText || '-'; $('interim').textContent = '';
    if (finalText) handle(finalText, 'Web Speech', sttMs);
  };
  rec.start(); setPressed(true);
  say('듣고 있습니다. 찾을 영상을 말씀해 주세요.');
}

async function startRecording() {
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
  catch { return say('마이크를 쓸 수 없어요. 주소창에서 마이크를 허용하거나 글자로 찾으세요.'); }
  chunks = [];
  recorder = new MediaRecorder(stream);
  recorder.ondataavailable = e => chunks.push(e.data);
  recorder.onstop = async () => {
    stream .getTracks().forEach(t => t.stop()); setPressed(false);
    const type = chunks[0]?.type || 'audio/webm';
    const blob = new Blob(chunks, { type });
    const form = new FormData(); form.append('file', blob, type.includes('ogg') ? 'speech.ogg' : type.includes('mp4') ? 'speech.m4a' : 'speech.webm');
    say('인식하는 중입니다.');
    const t0 = stopAt || performance.now(); stopAt = 0;
    try {
      const res = await api          ('/api/stt', { method: 'POST', body: form });
      const sttMs = Math.round(performance.now() - t0);
      $('heard').textContent = res.text || '-';
      if (res.text) handle(res.text, `서버 STT (${res.engine})`, `${sttMs} (서버 ${res.took_ms})`);
      else say('잘 듣지 못했습니다. 다시 말씀해 주세요.');
    } catch (e) { say(`서버 STT 실패: ${(e         ).message}`); }
  };
  recorder.start(); setPressed(true);
  say('듣고 있습니다. 찾을 영상을 말씀해 주세요.');
}

// ---------- 완료 기준 확인 ----------
$('check').onclick = async () => {
  const body = $('check-body'); body.replaceChildren();
  let pass = 0;
  for (const [q, want] of CHECKS) {
    const res                                                       = await api             ('/api/search', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(searchBody(q)) }).catch((e       ) => ({ error: e.message, results: [] }));
    const top = res.results[0]?.video_id ?? '-';
    const ok = top === want; pass += +ok;
    const tr = document.createElement('tr');
    const cells                                           = [[q], [want], [top], [ok ? '통과' : '실패', ok ? 'ok' : 'bad'], [res.took_ms ?? res.error]];
    for (const [txt, cls] of cells) {
      const td = document.createElement('td'); td.textContent = String(txt ?? ''); if (cls) td.className = cls; tr.append(td);
    }
    body.append(tr);
  }
  say(`완료 기준 확인: ${CHECKS.length}개 중 ${pass}개 통과`);
};

// ---------- 서버 상태 ----------
api        ('/api/health').then(h => {
  $('server').textContent = `서버 연결됨 · 영상 ${h.videos}개 · 검색: ${h.backend === 'postgres' ? `Postgres (임베딩 ${h.embed}, 리랭커 ${h.rerank})` : '메모리 BM25'} · 서버 STT: ${h.stt_engine ?? '꺼짐'}`;
  if (h.backend !== 'postgres') $('search-opts').disabled = true;
  if (!h.stt_engine) input('input[value=server]').parentElement .append(' (지금 꺼져 있음)');
}).catch(() => { $('server').textContent = '서버에 연결하지 못했어요. uvicorn을 실행한 뒤 http://localhost:8000 으로 여세요.'; });
if (!SR) { input('input[value=web]').disabled = true; input('input[value=server]').checked = true; }
