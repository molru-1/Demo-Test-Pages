/* voice-search-lite/index.ts에서 만든 파일. 직접 고치지 않는다 */ import { SR, listen } from '../stt-lite/listen.js';
                                                                                                                   

                                                                                                                                                                                        
                                                                                                                 
                                                                                                        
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
  if (!r.ok) {
    throw Object.assign(new Error(body.detail ? (typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)) : `HTTP ${r.status}`), { status: r.status });
  }
  return body;
}

function showResults(hits       , info                    ) {
  const list = $('results'); list.replaceChildren();
  for (const h of hits) {
    const li = document.createElement('li');
    const st = info ? ` · BM25 ${info.bm25_ranks[h.video_id] ?? '-'}위 · 벡터 ${info.vector_ranks[h.video_id] ?? '-'}위` : '';
    li.textContent = `${h.title} · ${h.channel} (${h.video_id}, 점수 ${h.score}${st})`;
    list.append(li);
  }
}

async function search(q        , how        , sttMs                  = '') {
  q = q.trim();
  if (!q) return say('검색어가 비어 있어요.');
  const t0 = performance.now();
  try {
    const res = await api             ('/api/search', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(searchBody(q)) });
    const rt = Math.round(performance.now() - t0);
    showResults(res.results, res.info);
    const i = res.info;
    $('meta').textContent = `[${res.backend}${i ? ` · ${i.mode}${i.reranked ? ' + 리랭커' : ''}` : ''}] 검색어 조각: ${res.tokens.join(', ') || '(없음)'} · 서버 ${res.took_ms}ms`
      + (i ? ` (BM25 ${i.bm25_ms} · 벡터 ${i.vector_ms} · 리랭크 ${i.rerank_ms})` : '') + ` · 왕복 ${rt}ms`;
    // 와이어프레임 v0.7 낭독기 문장
    say(res.results.length ? `${how === '글자' ? '' : '음성으로 검색함. '}"${q}" 검색 결과 ${res.results.length}개입니다. 1위: ${res.results[0].title}` : '찾지 못했습니다. 다른 말로 다시 말씀해 주세요.');
    addLog(how, q, sttMs, `${res.took_ms} / ${rt}`, res.results[0]?.video_id ?? '-');
    return res;
  } catch (e) { const { status, message } = e                               ; say(status === 503 ? message : `검색 실패: ${message}`); }  // 503 = 몰림: 서버 문장 그대로 읽어 줌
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
  showRows('intent', rows);
}

function showRows(id                    , rows            ) {
  const dl = $(id); dl.replaceChildren();
  for (const [k, v] of rows) { const dt = document.createElement('dt'); dt.textContent = k; dt.style.fontWeight = '600'; const dd = document.createElement('dd'); dd.textContent = v; dl.append(dt, dd); }
}

// ---------- 음성 에이전트 (최신) ----------
const TOOL_KO                         = { search_videos: '영상 검색', get_video: '영상 정보 보기', get_history: '시청 기록 보기', play_video: '재생', control_player: '플레이어 조작',
  get_now_playing: '재생 중인 영상 보기', search_channels: '채널 검색', subscribe: '구독', get_subscriptions: '구독 목록 보기', get_new_videos: '새 영상 보기',
  like_video: '좋아요', add_to_playlist: '나중에 볼 목록에 넣기', get_playlist: '나중에 볼 목록 보기', read_comments: '댓글 읽기', write_comment: '댓글 쓰기',
  get_live_streams: '라이브 목록 보기', send_chat: '채팅 보내기', donate: '후원', set_sleep_timer: '꺼짐 타이머', describe_scene: '화면 설명',
  set_reading_speed: '읽는 속도', open_page: '화면 이동' };
const newSession = () => `${Date.now()}-${Math.random().toString(36).slice(2)}`;
let session = newSession();
const useAgent = () => input('input[name=how]:checked').value === 'agent';

async function askAgent(text        , how        , sttMs                 ) {
  text = text.trim();
  if (!text) return say('말한 문장이 비어 있어요.');
  const mine = session, t0 = performance.now();
  const wait = setTimeout(() => say('잠시만요, 확인하고 있어요.'), 300);  // 규칙은 그 전에 끝나므로 LLM을 기다릴 때만 읽힌다
  let res;
  try { res = await api            ('/api/agent', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text, session }) }); }
  catch (e) { return say(`에이전트 실패: ${(e         ).message}`); }
  finally { clearTimeout(wait); }
  if (mine !== session) return;  // 기다리는 동안 '대화 처음부터'를 눌렀다
  const rt = Math.round(performance.now() - t0);
  showRows('agent', [
    ['말', text],
    ['답', res.answer],
    ['처리한 곳', res.llm_ms.length ? `LLM ${res.llm_ms.length}번 (${res.llm_ms.join(', ')}ms)` : res.error ? 'LLM (답을 받지 못함)' : '규칙 (LLM 0번)'],
    ['실행한 일', res.calls.map(([n, a]) => `${TOOL_KO[n] ?? n}${Object.keys(a).length ? ' ' + JSON.stringify(a) : ''}`).join(' → ') || '없음'],
    ['첫 동작까지', res.first_action_ms === null ? '동작 없음' : `${res.first_action_ms}ms`],
    ['답까지', `서버 ${res.took_ms}ms · 왕복 ${rt}ms`],
    ...(res.error ? [['오류', res.error]] : []),
  ]);
  $('playing').textContent = res.playing ? res.playing.title : '없음';
  showResults(res.results ?? []);
  $('meta').textContent = res.results ? `에이전트가 찾은 영상 ${res.results.length}개` : '이번 말에는 영상 검색을 하지 않았어요.';
  addLog(`${how} · 에이전트`, text, sttMs, `${res.took_ms} / ${rt}`, res.playing?.video_id ?? '-');
  say(res.answer);
}

$('reset').onclick = () => {
  session = newSession(); $('agent').replaceChildren(); $('results').replaceChildren(); $('meta').textContent = ''; $('playing').textContent = '없음';
  say('대화를 처음부터 시작합니다.');
};
for (const r of document.querySelectorAll                  ('input[name=how]')) r.onchange = () => { $('agent-box').hidden = !useAgent(); $('intent-box').hidden = useAgent(); };

async function handle(text        , how        , sttMs                  = '') {
  if (useAgent()) return askAgent(text, how, sttMs);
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

// ---------- 말하기 ----------
let listening                                   = null, recorder                       = null, stream                     = null, chunks         = [], stopAt = 0;
const searchBody = (q        ) => ({ q, k: 5, mode: $('mode-sel').value, rerank: $('rerank').checked });
const mode = () => input('input[name=mode]:checked').value;
const setPressed = (on         ) => { $('mic').setAttribute('aria-pressed', String(on)); $('mic').textContent = on ? '그만 듣기' : '말하기'; };

$('mic').onclick = async () => {
  if ($('mic').getAttribute('aria-pressed') === 'true') {   // 두 번째 클릭: 끝
    stopAt = performance.now();
    if (listening) listening.stop();
    if (recorder && recorder.state === 'recording') recorder.stop();
    return;
  }
  $('heard').textContent = '-'; $('interim').textContent = '';
  if (mode() === 'web') startWebSpeech(); else startRecording();
};

const MIC_OFF = '마이크를 쓸 수 없어요. 주소창에서 마이크를 허용하거나 글자로 찾으세요.';
const WHY                         = { NotAllowedError: MIC_OFF, 'not-allowed': MIC_OFF, aborted: '듣기를 취소했습니다.', 'no-speech': '잘 듣지 못했습니다. 다시 말씀해 주세요.' };

async function startWebSpeech() {
  if (!SR) return say('이 브라우저는 Web Speech 음성 인식을 지원하지 않아요. 서버 STT를 고르거나 글자로 찾으세요.');
  setPressed(true);
  listening = listen({ onStart: () => say('듣고 있습니다. 말씀해 주세요.'), onText: t => { $('interim').textContent = t; } });
  const r = await listening.done;
  listening = null; setPressed(false);
  const sttMs = stopAt ? Math.round(performance.now() - stopAt) : 0; stopAt = 0;
  $('heard').textContent = r.text || '-'; $('interim').textContent = r.how ? `(${r.how})` : '';
  if (r.text) handle(r.text, 'Web Speech', sttMs); else say(WHY[r.error || 'no-speech'] ?? `음성 인식 오류: ${r.error}`);
}

async function startRecording() {
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
  catch { return say(MIC_OFF); }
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
  say('듣고 있습니다. 말씀해 주세요.');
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
const noWeb = () => { input('input[value=web]').disabled = true; input('input[value=server]').checked = true; };
if (!SR) noWeb();
// Firefox 162는 한국어 서버 인식이 없고, start()가 오류 없이 바로 끝난다. 그래서 미리 물어본다.
SR?.available?.({ langs: ['ko-KR'], processLocally: false }).then(s => { if (s === 'unavailable') noWeb(); });
