/* search-test.ts에서 만든 파일. 직접 고치지 않는다 */ import { SAMPLE,                 } from './sample-data.js';
import * as S from './search-core.js';

                                                                                              
                                                                                                                                                                                             
                                                                                         
                                                                                  
const $ =                           (id   ) => document.getElementById(id)               ;
const say = (m        ) => { $('status').textContent = m; };
const METHODS = [
  { id: 'bm25', name: 'BM25', box: 'm-bm25' },
  { id: 'vec', name: '벡터', box: 'm-vec' },
  { id: 'hyb', name: '하이브리드(RRF)', box: 'm-hyb' },
  { id: 'rr', name: '하이브리드 + 리랭커', box: 'm-rr' },
]         ;
                                       

// ---------- 데이터 ----------
let data            , docs         , byId                    , bm25                                ;
let vecs                    = null, embed                 = null, embLabel = '';
function loadData(d            ) {
  data = d; docs = S.buildDocs(d); byId = new Map(docs.map(x => [x.id, x])); bm25 = S.buildBM25(docs);
  vecs = null; $('emb-status').textContent = '데이터가 바뀌어 벡터 색인을 다시 만들어야 해요.';
  $('data-info').textContent = `영상 ${d.videos.length}개 · 세그먼트 ${d.segments.length}개 · 평가 질문 ${d.queries.length}개`;
}
function validData(d                   ) {
  return d && Array.isArray(d.videos) && Array.isArray(d.segments) && Array.isArray(d.queries)
    && d.segments.every(s => typeof s.id === 'string' && typeof s.video_id === 'string' && typeof s.text === 'string')
    && d.queries.every(q => typeof q.q === 'string' && ['title', 'scene', 'none'].includes(q.type));
}
loadData(SAMPLE);
$('emb-status').textContent = '아직 없음. 처음에는 모델을 내려받느라 오래 걸려요.';
$('data-file').onchange = async () => {
  const f = $('data-file').files?.[0]; if (!f) return;
  try {
    const d = JSON.parse(await f.text());
    if (!validData(d)) throw new Error('형식이 달라요 (videos, segments, queries 확인)');
    loadData(d); say(`불러왔어요: ${f.name}`);
  } catch (err) { say(`불러오기 실패: ${(err         ).message}`); }
};
$('data-reset').onclick = () => { loadData(SAMPLE); say('샘플 데이터로 되돌렸어요.'); };

// ---------- 임베딩 ----------
$('emb-src').onchange = () => { $('emb-api').hidden = $('emb-src').value !== 'api'; };
async function buildIndex() {
  const btn = $('emb-build'); btn.disabled = true;
  const st = $('emb-status');
  try {
    const src = $('emb-src').value;
    if (src === 'api') {
      if (!$('emb-key').value) throw new Error('API 키를 넣어 주세요');
      if (!confirm(`세그먼트 ${docs.length}개를 임베딩 API로 보내요. 비용이 들 수 있어요. 진행할까요?`)) return;
      const f = S.makeApiEmbedder({ baseUrl: $('emb-url').value, key: $('emb-key').value, model: $('emb-model').value });
      embed = texts => f(texts); embLabel = `API ${$('emb-model').value}`;
    } else {
      const model = src.slice('browser:'.length);
      st.textContent = '모델 불러오는 중…';
      embed = await S.makeBrowserEmbedder(model, m => { st.textContent = m; });
      embLabel = model.split('/')[1];
    }
    const t0 = performance.now();
    const out             = [];
    for (let i = 0; i < docs.length; i += 16) {
      out.push(...await embed(docs.slice(i, i + 16).map(d => d.text_for_index), 'passage'));
      st.textContent = `색인 중: ${Math.min(i + 16, docs.length)} / ${docs.length}`;
    }
    vecs = out;
    st.textContent = `준비됨: ${embLabel}, ${docs.length}개를 ${((performance.now() - t0) / 1000).toFixed(1)}초에 색인 (차원 ${vecs[0]?.length})`;
    say('벡터 색인 준비됨');
  } catch (err) {
    vecs = null; st.textContent = `실패: ${(err         ).message}`; say('벡터 색인 실패');
  } finally { btn.disabled = false; }
}
$('emb-build').onclick = buildIndex;

// ---------- 검색 ----------
function reranker() {
  if (!$('rr-on').checked) throw new Error('리랭커 설정에서 "사용"을 켜 주세요');
  return S.makeApiReranker({ baseUrl: $('rr-url').value, key: $('rr-key').value, model: $('rr-model').value });
}
// 같은 질문의 임베딩은 한 번만 만들고, 그 시간을 벡터 계열 방법의 지연에 더해요.
                                                           
async function queryVec(q        , cache            ) {
  if (!cache.has(q)) {
    const t0 = performance.now();
    const [v] = await embed ([q], 'query');
    cache.set(q, { v, ms: performance.now() - t0 });
  }
  return cache.get(q) ;
}
async function search(method              , q        , cache            ) {
  const needVec = method === 'vec' || method === 'hyb' || (method === 'rr' && vecs);
  if ((method === 'vec' || method === 'hyb') && !vecs) throw new Error('벡터 색인을 먼저 만드세요');
  let extra = 0, qv                  = null;
  if (needVec) { const r = await queryVec(q, cache); qv = r.v; extra = r.ms; }
  const t0 = performance.now();
  let list;
  if (method === 'bm25') list = bm25(q);
  else if (method === 'vec') list = S.vectorSearch(qv , docs, vecs );
  else {
    const base = vecs ? S.rrf([bm25(q), S.vectorSearch(qv , docs, vecs)], +$('rrf-k').value || 60) : bm25(q);
    if (method === 'hyb') list = base;
    else {
      const cand = base.slice(0, +$('rr-n').value || 20);
      const scored = await reranker()(q, cand.map(c => byId.get(c.id) .text_for_index));
      list = scored.sort((a, b) => b.score - a.score).map(s => ({ id: cand[s.index].id, score: s.score }));
    }
  }
  return { list, ms: performance.now() - t0 + extra };
}
const chosen = () => METHODS.filter(m => $(m.box).checked);
// 벡터·하이브리드를 골랐는데 색인이 없으면 먼저 만들어요. 못 만들면 false
async function ensureIndex() {
  if (vecs || !chosen().some(m => m.id === 'vec' || m.id === 'hyb')) return true;
  say('벡터 색인이 없어 먼저 만드는 중… (처음에는 모델을 내려받느라 오래 걸려요)');
  await buildIndex();
  if (!vecs) say(`벡터 색인을 만들지 못했어요: ${$('emb-status').textContent}. 벡터·하이브리드를 끄거나 임베딩 설정을 확인하세요.`);
  return !!vecs;
}

// ---------- 전체 실행 ----------
                                                                                                                                                      
let lastRows        = [];
const pct = (v        ) => `${(v * 100).toFixed(0)}%`;
$('run-all').onclick = async () => {
  const methods = chosen();
  if (!methods.length) return say('방법을 하나 이상 고르세요.');
  if (methods.some(m => m.id === 'rr') && !confirm(`리랭커 API를 질문 ${data.queries.length}번 불러요. 비용이 들 수 있어요. 진행할까요?`)) return;
  $('run-all').disabled = true;
  if (!await ensureIndex()) { $('run-all').disabled = false; return; }
  const rows        = [];
  const cache             = new Map();
  try {
    for (const [i, query] of data.queries.entries()) {
      say(`실행 중: ${i + 1} / ${data.queries.length} "${query.q}"`);
      for (const m of methods) {
        try {
          const { list, ms } = await search(m.id, query.q, cache);
          const ids = list.slice(0, 10).map(r => r.id);
          rows.push({ q: query.q, type: query.type, method: m.name, rank: query.type === 'none' ? null : S.firstHitRank(ids, query, byId), ms, top1: ids[0] ?? '', top1score: list[0]?.score ?? null });
        } catch (err) {
          rows.push({ q: query.q, type: query.type, method: m.name, error: (err         ).message });
        }
      }
    }
    lastRows = rows; renderSummary(methods, rows); renderDetail(methods, rows);
    $('csv').disabled = false;
    const errs = rows.filter(r => r.error);
    say(errs.length ? `끝났어요. 오류 ${errs.length}건: ${errs[0].error}` : '끝났어요. 요약과 질문별 결과를 확인하세요.');
  } finally { $('run-all').disabled = false; }
};

function renderSummary(methods          , rows       ) {
  const body = $('sum').tBodies[0]; body.replaceChildren();
  for (const m of methods) {
    const graded = rows.filter(r => r.method === m.name && r.type !== 'none' && !r.error);
    const all = rows.filter(r => r.method === m.name && !r.error);
    const hit = (k        ) => graded.length ? graded.filter(r => r.rank && r.rank <= k).length / graded.length : 0;
    const mrr = graded.length ? graded.reduce((s, r) => s + (r.rank ? 1 / r.rank : 0), 0) / graded.length : 0;
    const ms = all.length ? all.reduce((s, r) => s + r.ms , 0) / all.length : 0;
    const tr = document.createElement('tr');
    const cells = [m.name, graded.length, pct(hit(1)), pct(hit(3)), pct(hit(5)), mrr.toFixed(3), ms.toFixed(2)];
    cells.forEach((v, i) => { const c = document.createElement(i ? 'td' : 'th'); if (!i) c.scope = 'row'; else c.className = 'num'; c.textContent = String(v); tr.append(c); });
    body.append(tr);
  }
}

function renderDetail(methods          , rows       ) {
  const head = document.createElement('tr');
  ['질문', '유형', ...methods.map(m => m.name)].forEach(t => { const th = document.createElement('th'); th.scope = 'col'; th.textContent = t; head.append(th); });
  $('detail').tHead .replaceChildren(head);
  const body = $('detail').tBodies[0]; body.replaceChildren();
  for (const query of data.queries) {
    const tr = document.createElement('tr');
    const th = document.createElement('th'); th.scope = 'row'; th.textContent = query.q; tr.append(th);
    const td0 = document.createElement('td'); td0.textContent = query.type; tr.append(td0);
    for (const m of methods) {
      const r = rows.find(x => x.q === query.q && x.method === m.name);
      const td = document.createElement('td');
      if (!r || r.error) { td.textContent = '오류'; td.className = 'bad'; }
      else if (query.type === 'none') { td.textContent = r.top1 ? `1등 ${r.top1}` : '결과 없음'; td.className = r.top1 ? 'warn' : 'ok'; }
      else { td.textContent = r.rank ? `${r.rank}위` : '없음'; td.className = r.rank === 1 ? 'ok' : r.rank ? 'warn' : 'bad'; }
      tr.append(td);
    }
    body.append(tr);
  }
}

$('csv').onclick = () => {
  const cols = ['q', 'type', 'method', 'rank', 'ms', 'top1', 'top1score', 'error']         ;
  const esc = (v         ) => v == null ? '' : `"${String(v).replace(/"/g, '""')}"`;
  const meta = `# 임베딩: ${vecs ? embLabel : '없음'}, RRF k=${$('rrf-k').value}, 리랭커: ${$('rr-on').checked ? $('rr-model').value : '없음'}`;
  const csv = '\uFEFF' + [meta, cols.join(','), ...lastRows.map(r => cols.map(c => esc(r[c])).join(','))].join('\n');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
  a.download = `search-test-${new Date().toISOString().slice(0, 16).replace(/[:T]/g, '')}.csv`;
  a.click(); URL.revokeObjectURL(a.href);
};

// ---------- 질문 하나 ----------
async function runOne() {
  const q = $('q').value.trim();
  if (!q) return say('질문을 적어 주세요.');
  if (!await ensureIndex()) return;
  const box = $('one'); box.replaceChildren();
  const cache             = new Map();
  for (const m of chosen()) {
    const card = document.createElement('section'); card.className = 'card';
    const h = document.createElement('h3'); h.textContent = m.name; card.append(h);
    try {
      const { list, ms } = await search(m.id, q, cache);
      const p = document.createElement('p'); p.className = 'small'; p.textContent = `${ms.toFixed(1)}ms`; card.append(p);
      const ol = document.createElement('ol');
      for (const r of list.slice(0, 5)) {
        const d = byId.get(r.id) ;
        const li = document.createElement('li');
        li.textContent = `${d.title} ${S.fmtTime(d.start ?? 0)} · ${S.kindName(d.kind)} · ${d.speaker ? d.speaker + ': ' : ''}${d.text} (점수 ${r.score.toFixed(3)})`;
        ol.append(li);
      }
      if (!list.length) { const li = document.createElement('li'); li.textContent = '결과 없음'; ol.append(li); }
      card.append(ol);
    } catch (err) { const p = document.createElement('p'); p.className = 'bad'; p.textContent = (err         ).message; card.append(p); }
    box.append(card);
  }
  say(`"${q}" 검색 결과를 6번 영역에 보여 줬어요.`);
}
$('run-one').onclick = runOne;
$('q').addEventListener('keydown', e => { if (e.key === 'Enter') runOne(); });
