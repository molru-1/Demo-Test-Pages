/* rag-test.ts에서 만든 파일. 직접 고치지 않는다 */ import { SAMPLE } from './sample-data.js';
import * as S from './search-core.js';

                                                                                                    
                                                                                                                                          
                                                                                                                             
const $ =                           (id   ) => document.getElementById(id)               ;
const say = (m        ) => { $('status').textContent = m; };

// ---------- 데이터와 검색 ----------
const docs = S.buildDocs(SAMPLE);
const byId = new Map(docs.map(d => [d.id, d]));
const bm25 = S.buildBM25(docs);
const QUERIES = SAMPLE.queries;
let embed                 = null, vecs                    = null;

async function ensureVectors() {
  if (vecs) return;
  const st = $('ret-status');
  embed = await S.makeBrowserEmbedder('Xenova/multilingual-e5-small', m => { st.textContent = m; });
  const out             = [];
  for (let i = 0; i < docs.length; i += 16) out.push(...await embed(docs.slice(i, i + 16).map(d => d.text_for_index), 'passage'));
  vecs = out;
  st.textContent = '데이터: 샘플(가짜 데이터). 벡터 색인 준비됨.';
}
async function retrieve(q        ) {
  const t0 = performance.now();
  let list;
  if ($('ret').value === 'hyb') {
    await ensureVectors();
    const t1 = performance.now(); // 모델 준비 시간은 빼고 잼
    const [qv] = await embed ([q], 'query');
    list = S.rrf([bm25(q), S.vectorSearch(qv, docs, vecs )]);
    return { ids: list.slice(0, +$('k').value || 5).map(r => r.id), ms: performance.now() - t1 };
  }
  list = bm25(q);
  return { ids: list.slice(0, +$('k').value || 5).map(r => r.id), ms: performance.now() - t0 };
}

// ---------- 프롬프트 ----------
const SYSTEM = [
  '너는 시각장애인을 위한 영상 검색 도우미야.',
  '아래 [자료]에 있는 내용만 근거로 질문에 답해.',
  '답은 화면 읽기 프로그램과 음성으로 읽히니까, 한국어 1~2문장으로 짧게 쓰고 목록이나 마크다운은 쓰지 마.',
  '답에는 영상 제목과 시각(분:초)을 넣고, 근거로 쓴 자료의 id를 문장 끝에 [v1-s3]처럼 대괄호로 붙여.',
  '자료에 답이 없으면 다른 말 없이 "찾지 못했습니다."라고만 답해.',
].join('\n');
function userPrompt(q        , ids          ) {
  const lines = ids.map(id => {
    const d = byId.get(id) ;
    return `[${id}] ${d.title} · ${S.fmtTime(d.start ?? 0)} · ${S.kindName(d.kind)} · ${d.speaker ? d.speaker + ': ' : ''}${d.text}`;
  });
  return `[자료]\n${lines.join('\n') || '(검색 결과 없음)'}\n\n[질문] ${q}`;
}

// ---------- LLM 호출 ----------
// Anthropic SDK와 OpenAI 호환 API에서 쓰는 부분만 적은 타입
                                                                                                                                                             
                                                                                
                                                                                                                        
                                                                      
                                                                                                                                           
                                                                                               
 
                     
                                                                         
                 
                                                               
 
                                                                                                

let AnthropicSDK             = null;
async function anthropicClient() {
  // shortcut: 빌드 없이 쓰려고 esm.sh에서 SDK 최신을 받음, 동작이 바뀌면 버전 고정
  AnthropicSDK ??= (await import('https://esm.sh/@anthropic-ai/sdk')).default;
  // 로컬 테스트 페이지라 브라우저에서 바로 부름. 키는 사용자가 직접 넣고 저장하지 않음
  return new AnthropicSDK ({ apiKey: $('key').value, baseURL: $('base').value.replace(/\/$/, ''), dangerouslyAllowBrowser: true });
}
function anthropicError(e         ) {
  const A = AnthropicSDK;
  if (A && e instanceof A.AuthenticationError) return '키가 틀렸어요 (401)';
  if (A && e instanceof A.PermissionDeniedError) return '이 키로는 이 모델을 쓸 수 없어요 (403)';
  if (A && e instanceof A.NotFoundError) return '모델이나 주소를 찾을 수 없어요 (404)';
  if (A && e instanceof A.RateLimitError) return '요청 한도를 넘었어요 (429)';
  if (A && e instanceof A.APIError) return `HTTP ${e.status ?? ''}: ${e.message}`;
  return (e         ).message;
}
const usesFallback = () => $('fallback').checked && !/haiku/i.test($('model').value);

async function callLLM(system        , user        )                  {
  const model = $('model').value.trim();
  if (!$('key').value) throw new Error('API 키를 넣어 주세요');
  if ($('provider').value === 'anthropic') {
    const client = await anthropicClient();
    const params                          = { model, max_tokens: 16000, system, messages: [{ role: 'user', content: user }] };
    if ($('effort').value) params.output_config = { effort: $('effort').value };
    try {
      const res = usesFallback()
        ? await client.beta.messages.create({ ...params, betas: ['server-side-fallback-2026-07-01'], fallbacks: 'default' })
        : await client.messages.create(params);
      const text = res.content.filter(b => b.type === 'text').map(b => b.text).join('').trim();
      return { text, stop: res.stop_reason, model: res.model, inTok: res.usage?.input_tokens, outTok: res.usage?.output_tokens };
    } catch (e) { throw new Error(anthropicError(e)); }
  }
  // OpenAI 호환: 답이 짧아서 max_tokens는 보내지 않아요(모델마다 이름이 달라 400이 나기도 해요)
  const res = await fetch(`${$('base').value.replace(/\/$/, '')}/chat/completions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${$('key').value}` },
    body: JSON.stringify({ model, messages: [{ role: 'system', content: system }, { role: 'user', content: user }] }),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}: ${(await res.text()).slice(0, 200)}`);
  const j            = await res.json();
  const c = j.choices?.[0];
  return { text: (c?.message?.content ?? '').trim(), stop: c?.finish_reason, model: j.model ?? model, inTok: j.usage?.prompt_tokens, outTok: j.usage?.completion_tokens };
}

$('list-models').onclick = async () => {
  if (!$('key').value) return say('API 키를 먼저 넣어 주세요.');
  say('모델 목록 불러오는 중…');
  try {
    const ids           = [];
    if ($('provider').value === 'anthropic') {
      const client = await anthropicClient();
      for await (const m of client.models.list()) ids.push(m.id);
    } else {
      const res = await fetch(`${$('base').value.replace(/\/$/, '')}/models`, { headers: { Authorization: `Bearer ${$('key').value}` } });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const { data }                             = await res.json();
      ids.push(...data.map(m => m.id));
    }
    $('model-list').replaceChildren(...ids.map(id => Object.assign(document.createElement('option'), { value: id })));
    say(`모델 ${ids.length}개를 불러왔어요. 모델 칸에서 고르세요.`);
  } catch (e) { say(`모델 목록 실패: ${$('provider').value === 'anthropic' ? anthropicError(e) : (e         ).message}`); }
};

$('provider').onchange = () => {
  const a = $('provider').value === 'anthropic';
  $('base').value = a ? 'https://api.anthropic.com' : 'https://api.openai.com/v1';
  $('model').value = a ? 'claude-opus-5-5' : '';
  $('anth-only').hidden = !a;
};

// ---------- 한 질문 실행과 채점 ----------
                                          
                                                         
                                                                         
                                                                                                                        
 
const results           = [];
async function runQuery(query                                                                  ) {
  const r         = { q: query.q, type: query.type, label: `${$('model').value} · ${$('ret').value === 'hyb' ? '하이브리드' : 'BM25'} · K=${$('k').value}${$('provider').value === 'anthropic' && $('effort').value ? ' · ' + $('effort').value : ''}` };
  try {
    const ret = await retrieve(query.q);
    const user = userPrompt(query.q, ret.ids);
    $('prompt').textContent = `[system]\n${SYSTEM}\n\n[user]\n${user}`;
    const t1 = performance.now();
    const out = await callLLM(SYSTEM, user);
    const t2 = performance.now();
    Object.assign(r, out, { retMs: ret.ms, llmMs: t2 - t1, totalMs: ret.ms + (t2 - t1), retrieved: ret.ids });
    r.cited = [...new Set([...out.text.matchAll(/\[([\w-]+)\]/g)].map(m => m[1]))];
    r.uncited = r.cited.filter(id => !ret.ids.includes(id)).length; // 자료에 없는 id를 지어낸 수
    r.notFound = out.text.includes('찾지 못했습니다');
    if (query.type === 'free') {
      r.correct = null; // 직접 적은 질문은 정답이 없어 채점하지 않아요
    } else if (query.type === 'none') {
      r.correct = r.notFound && r.cited.length === 0;
    } else {
      r.retHit = S.firstHitRank(ret.ids, query, byId) != null;
      r.correct = r.cited.some(id => S.firstHitRank([id], query, byId) === 1);
    }
    r.refused = r.stop === 'refusal';
  } catch (e) { r.error = (e         ).message; }
  results.push(r); render();
  return r;
}

const pct = (n        , d        ) => d ? `${Math.round(n / d * 100)}% (${n}/${d})` : '-';
const avg = (a          ) => a.length ? a.reduce((s, x) => s + x, 0) / a.length : null;
function render() {
  const log = $('log').tBodies[0]; log.replaceChildren();
  for (const r of [...results].reverse()) {
    const tr = document.createElement('tr');
    const verdict = r.error ? '오류' : r.refused ? '거절' : r.correct == null ? '채점 안 함' : r.correct ? '맞음' : '틀림';
    const cells                                                  = [
      [r.q, 'th'], [r.type], [r.error ?? r.text], [(r.cited ?? []).join(', ')],
      [verdict, null, r.correct ? 'ok' : 'bad'],
      [r.retHit == null ? '-' : r.retHit ? '예' : '아니요'],
      [r.error ? '' : `${r.retMs .toFixed(0)} / ${r.llmMs .toFixed(0)}`, null, 'num'],
      [r.inTok != null ? `${r.inTok} / ${r.outTok}` : '', null, 'num'],
      [r.error ? r.label : `${r.model} · ${r.stop ?? ''}`],
    ];
    for (const [v, tag, cls] of cells) {
      const c = document.createElement(tag || 'td');
      if (tag === 'th') c.scope = 'row';
      if (cls) c.className = cls;
      c.textContent = v ?? '';
      tr.append(c);
    }
    log.append(tr);
  }
  const groups = new Map                  ();
  for (const r of results) { if (!groups.has(r.label)) groups.set(r.label, []); groups.get(r.label) .push(r); }
  const sum = $('sum').tBodies[0]; sum.replaceChildren();
  for (const [label, list] of groups) {
    const ok = list.filter(r => !r.error);
    const graded = ok.filter(r => r.type === 'title' || r.type === 'scene'), none = ok.filter(r => r.type === 'none');
    const tr = document.createElement('tr');
    const cells = [
      label, list.length,
      pct(graded.filter(r => r.correct).length, graded.length),
      pct(none.filter(r => r.correct).length, none.length),
      pct(graded.filter(r => r.retHit).length, graded.length),
      ok.reduce((s, r) => s + r.uncited , 0),
      avg(ok.map(r => r.totalMs ))?.toFixed(0) ?? '-',
      avg(ok.map(r => r.llmMs ))?.toFixed(0) ?? '-',
      ok.length ? `${avg(ok.map(r => r.inTok ?? 0)) .toFixed(0)} / ${avg(ok.map(r => r.outTok ?? 0)) .toFixed(0)}` : '-',
      `${list.length - ok.length} / ${ok.filter(r => r.refused).length}`,
    ];
    cells.forEach((v, i) => { const c = document.createElement(i ? 'td' : 'th'); if (!i) c.scope = 'row'; else c.className = 'num'; c.textContent = String(v); tr.append(c); });
    sum.append(tr);
  }
  $('csv').disabled = !results.length;
}

// ---------- 버튼 ----------
const busy = (on         ) => { for (const id of ['ask', 'run-all', 'list-models']         ) $(id).disabled = on; };
$('ask').onclick = async () => {
  const q = $('q').value.trim();
  if (!q) return say('질문을 적어 주세요.');
  const known = QUERIES.find(x => x.q === q);
  busy(true); say('답변 기다리는 중…');
  try {
    const r = await runQuery(known ?? { q, type: 'free' });
    say(r.error ? `오류: ${r.error}` : `답변: ${r.text}`);
  } finally { busy(false); }
};
$('q').addEventListener('keydown', e => { if (e.key === 'Enter') $('ask').click(); });
$('run-all').onclick = async () => {
  if (!$('key').value) return say('API 키를 넣어 주세요.');
  if (!confirm(`평가 질문 ${QUERIES.length}개로 LLM을 ${QUERIES.length}번 불러요. 비용이 들어요. 진행할까요?`)) return;
  busy(true);
  try {
    for (const [i, q] of QUERIES.entries()) {
      say(`실행 중: ${i + 1} / ${QUERIES.length} "${q.q}"`);
      const r = await runQuery(q);
      if (r.error && /401|403|키/.test(r.error)) { say(`멈췄어요: ${r.error}`); return; }
    }
    say('끝났어요. 요약을 확인하세요.');
  } finally { busy(false); }
};
$('clear').onclick = () => { results.length = 0; render(); say('결과를 지웠어요.'); };
$('csv').onclick = () => {
  const cols = ['label', 'q', 'type', 'text', 'cited', 'correct', 'retHit', 'uncited', 'retMs', 'llmMs', 'totalMs', 'inTok', 'outTok', 'model', 'stop', 'error']         ;
  const esc = (v         ) => v == null ? '' : `"${String(Array.isArray(v) ? v.join(' ') : v).replace(/"/g, '""')}"`;
  const csv = '\uFEFF' + [cols.join(','), ...results.map(r => cols.map(c => esc(r[c])).join(','))].join('\n');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
  a.download = `rag-test-${new Date().toISOString().slice(0, 16).replace(/[:T]/g, '')}.csv`;
  a.click(); URL.revokeObjectURL(a.href);
};
