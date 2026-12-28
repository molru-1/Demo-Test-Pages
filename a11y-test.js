/* a11y-test.ts에서 만든 파일. 직접 고치지 않는다 */                                                                                                  
                                                                                                      
                                                                                                                    
const $ =                           (id   ) => document.getElementById(id)               ;
const say = (m        ) => { $('status').textContent = m; };
const AXE_CDN = 'https://cdn.jsdelivr.net/npm/axe-core@4/axe.min.js'; // shortcut: 4.x 최신, 결과가 바뀌면 버전 고정
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'];

// ---------- 간이 이름 계산 ----------
function accName(el                                                      , doc = el.ownerDocument) {
  const clean = (s                ) => (s || '').replace(/\s+/g, ' ').trim();
  const lb = el.getAttribute('aria-labelledby');
  if (lb) return clean(lb.split(/\s+/).map(id => doc.getElementById(id)?.textContent).join(' '));
  if (el.getAttribute('aria-label')) return clean(el.getAttribute('aria-label'));
  if (el.id) { const l = doc.querySelector(`label[for="${CSS.escape(el.id)}"]`); if (l) return clean(l.textContent); }
  const wrap = el.closest('label'); if (wrap) return clean(wrap.textContent);
  if (el.alt) return clean(el.alt);
  const txt = clean(el.textContent);
  if (txt) return txt;
  return clean(el.title || el.placeholder || '');
}
{
  const d = document.implementation.createHTMLDocument('t');
  d.body.innerHTML = '<span id="x">마이크</span><button aria-labelledby="x">🎤</button><button aria-label="설정">⚙</button><label for="q">검색어</label><input id="q"><button></button>';
  const [b1, b2] = d.querySelectorAll('button');
  console.assert(accName(b1, d) === '마이크', '이름: aria-labelledby');
  console.assert(accName(b2, d) === '설정', '이름: aria-label');
  console.assert(accName(d.getElementById('q') , d) === '검색어', '이름: label for');
  console.assert(accName(d.querySelectorAll('button')[2], d) === '', '이름: 없음');
}

// ---------- 자동 검사 ----------
function loadFrame(url        , width        ) {
  return new Promise                   ((res, rej) => {
    const f = $('frame');
    f.width = width;
    f.onload = () => res(f);
    f.onerror = () => rej(new Error('페이지를 열지 못했어요'));
    f.src = url;
  });
}
// axe-core에서 쓰는 부분만 적은 타입
                                                                                                                            
                                                              
                                                                                                
function addAxe(doc          , win           ) {
  if (win.axe) return Promise.resolve();
  return new Promise((res, rej) => {
    const s = doc.createElement('script');
    s.src = AXE_CDN;
    s.onload = res;
    s.onerror = () => rej(new Error('axe-core를 불러오지 못했어요(인터넷 연결 확인)'));
    doc.head.append(s);
  });
}
const cell = (tr             , v                  , cls                , tag              = 'td') => { const c = document.createElement(tag); if (tag === 'th') c.scope = 'row'; if (cls) c.className = cls; c.textContent = String(v ?? ''); tr.append(c); return c; };

$('run').onclick = async () => {
  const path = $('custom').value.trim() || $('target').value;
  const url = new URL(path, location.href);
  if (url.origin !== location.origin) return say('같은 서버(같은 출처)의 페이지만 검사할 수 있어요.');
  $('run').disabled = true;
  say(`여는 중: ${url.pathname}`);
  try {
    const head = await fetch(url.href, { method: 'HEAD' });
    if (!head.ok) throw new Error(`페이지가 없어요 (HTTP ${head.status})`);
    const f = await loadFrame(url.href, $('width').value);
    const doc = f.contentDocument , win            = f.contentWindow ;
    await new Promise(r => setTimeout(r, 800)); // 페이지 스크립트가 화면을 다 그릴 때까지 잠깐 기다림
    say('자동 검사 중…');
    await addAxe(doc, win);
    const res = await win.axe .run(doc, { runOnly: { type: 'tag', values: TAGS }, resultTypes: ['violations', 'incomplete'] });
    renderAuto(res);
    renderStructure(doc);
    loadManual();
    const nodes = res.violations.reduce((s, v) => s + v.nodes.length, 0);
    const el = doc.documentElement;
    const hscroll = el.scrollWidth > el.clientWidth + 1; // WCAG 1.4.10 리플로우: 좁은 화면에서 가로 스크롤이 생기면 안 됨
    $('auto-sum').textContent += hscroll ? ` · 너비 ${$('width').value}에서 가로 스크롤 있음(페이지 너비 ${el.scrollWidth}px)` : ` · 너비 ${$('width').value}에서 가로 스크롤 없음`;
    $('auto-sum').className = hscroll ? 'bad' : '';
    say(`검사 끝: 위반 규칙 ${res.violations.length}개(요소 ${nodes}개), 확인 필요 ${res.incomplete.length}개${hscroll ? ', 가로 스크롤 있음' : ''}`);
  } catch (e) { say(`검사 실패: ${(e         ).message}`); }
  finally { $('run').disabled = false; }
};

const IMPACT                         = { critical: '치명', serious: '심각', moderate: '보통', minor: '경미' };
function renderAuto(res           ) {
  const order = ['critical', 'serious', 'moderate', 'minor'];
  const v = [...res.violations].sort((a, b) => order.indexOf(a.impact) - order.indexOf(b.impact));
  const body = $('viol').tBodies[0]; body.replaceChildren();
  for (const r of v) {
    const tr = document.createElement('tr');
    cell(tr, IMPACT[r.impact] ?? r.impact, `impact-${r.impact}`);
    cell(tr, r.id, null, 'th');
    cell(tr, r.help);
    cell(tr, r.nodes.length, 'num');
    cell(tr, r.nodes[0]?.target?.join(' ') ?? '');
    const c = cell(tr, '');
    const a = document.createElement('a'); a.href = r.helpUrl; a.target = '_blank'; a.rel = 'noopener'; a.textContent = r.tags.filter(t => /^wcag\d/.test(t)).join(', ') || '모범 사례'; c.append(a);
    body.append(tr);
  }
  if (!v.length) { const tr = document.createElement('tr'); cell(tr, '자동 검사로 찾은 위반이 없어요.', 'ok').colSpan = 6; body.append(tr); }
  const ib = $('incomp').tBodies[0]; ib.replaceChildren();
  for (const r of res.incomplete) {
    const tr = document.createElement('tr');
    cell(tr, r.id, null, 'th'); cell(tr, r.help); cell(tr, r.nodes.length, 'num'); cell(tr, r.nodes[0]?.target?.join(' ') ?? '');
    ib.append(tr);
  }
  $('auto-sum').textContent = `기준: ${TAGS.join(', ')}`;
}

// ---------- 구조 보기 ----------
const visible = (el             ) => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length) && getComputedStyle(el).visibility !== 'hidden';
function li(list             , text        , cls         ) { const l = document.createElement('li'); l.textContent = text; if (cls) l.className = cls; list.append(l); }
function renderStructure(doc          ) {
  // 제목
  const heads = $('heads'); heads.replaceChildren();
  let prev = 0, h1 = 0;
  for (const h of doc.querySelectorAll             ('h1,h2,h3,h4,h5,h6,[role=heading]')) {
    const lv = +(h.getAttribute('aria-level') || h.tagName.slice(1)) || 2;
    if (lv === 1) h1++;
    const skip = prev && lv > prev + 1;
    li(heads, `${'　'.repeat(lv - 1)}H${lv} ${accName(h, doc)}${skip ? ' ← 단계 건너뜀' : ''}`, skip ? 'bad' : '');
    prev = lv;
  }
  if (!heads.children.length) li(heads, '제목이 없어요', 'bad');
  if (h1 !== 1) li(heads, `H1이 ${h1}개예요(1개 권장)`, 'warn');
  // 랜드마크
  const lands = $('lands'); lands.replaceChildren();
  const LM = 'main,nav,aside,header,footer,form[aria-label],form[aria-labelledby],section[aria-label],section[aria-labelledby],[role=main],[role=navigation],[role=banner],[role=contentinfo],[role=complementary],[role=search],[role=region]';
  let hasMain = false;
  for (const el of doc.querySelectorAll             (LM)) {
    const role = el.getAttribute('role') || el.tagName.toLowerCase();
    if (role === 'main') hasMain = true;
    li(lands, `${role}${accName(el, doc) && !['main', 'header', 'footer'].includes(role) ? ': ' + accName(el, doc).slice(0, 40) : ''}`);
  }
  if (!hasMain) li(lands, 'main이 없어요', 'bad');
  // 상태 알림
  const lives = $('lives'); lives.replaceChildren();
  for (const el of doc.querySelectorAll('[aria-live],[role=status],[role=alert],[role=log]')) {
    const pol = el.getAttribute('aria-live') || ({ status: 'polite', alert: 'assertive', log: 'polite' }                          )[el.getAttribute('role') ];
    li(lives, `${el.getAttribute('role') ? 'role=' + el.getAttribute('role') + ' ' : ''}aria-live=${pol}: "${(el.textContent || '').trim().slice(0, 40)}"`);
  }
  if (!lives.children.length) li(lives, '상태 알림 영역이 없어요(결과 개수·오류를 알릴 곳 필요)', 'warn');
  // Tab 순서
  const tabs = $('tabs'); tabs.replaceChildren();
  const FOCUS = 'a[href],button,input:not([type=hidden]),select,textarea,summary,iframe,[tabindex],[contenteditable=""],[contenteditable=true],audio[controls],video[controls]';
  const els = [...doc.querySelectorAll                  (FOCUS)].filter(el => !el.disabled && el.tabIndex >= 0 && (visible(el) || el.matches('a[href^="#"]')));
  const pos = els.filter(el => el.tabIndex > 0).sort((a, b) => a.tabIndex - b.tabIndex);
  const ordered = [...pos, ...els.filter(el => el.tabIndex === 0)];
  ordered.forEach((el, i) => {
    const role = el.getAttribute('role') || el.tagName.toLowerCase() + (el.type && el.tagName === 'INPUT' ? `[${el.type}]` : '');
    const name = accName(el, doc);
    const firstBad = i === 0 && !(el.matches('a[href^="#"]') && /본문|skip/i.test(name));
    li(tabs, `${role} · ${name || '⚠ 이름 없음'}${firstBad ? ' ← 첫 Tab이 "본문 바로가기"가 아니에요' : ''}${el.tabIndex > 0 ? ' (tabindex>0: 순서가 꼬이기 쉬움)' : ''}`, firstBad || !name ? 'first-bad' : '');
  });
}

// ---------- 직접 확인 기록 ----------
const ITEMS = [
  '첫 Tab이 "본문 바로가기"이고, 누르면 본문으로 이동한다',
  '제목(H) 이동만으로 화면 구조를 훑을 수 있다',
  '모든 버튼·링크가 이름과 역할을 읽는다 (예: "말로 찾기, 버튼")',
  '키보드만으로 모든 기능을 쓸 수 있고, 포커스 테두리가 잘 보인다',
  '마이크를 누르면 "듣는 중"을 알리고, 스크린 리더 음성이 인식 결과에 섞이지 않는다',
  '검색이 끝나면 포커스를 옮기지 않고 "결과 N건"을 읽는다',
  '결과 없음·마이크 거부 때 안내를 읽고, 포커스가 다시 말하기/글자로 검색으로 간다',
  '화면이 바뀌면 포커스가 새 화면의 제목이나 첫 요소로 간다',
  '재생 컨트롤(재생, 10초 이동, 볼륨, 해설·자막 전환)의 이름과 상태(켜짐/꺼짐, 70%)를 읽는다',
  '볼륨 같은 슬라이더를 방향키·위아래 쓸기로 조절할 수 있다',
  '한 글자 단축키가 스크린 리더 단축키와 부딪히지 않는다(또는 설정에서 끌 수 있다)',
  '자동 재생·해설 음성이 스크린 리더 음성을 가리지 않는다',
  '연결 끊김 같은 오류를 바로 읽는다',
  '200% 확대(또는 너비 360)에서도 가로 스크롤 없이 읽고 쓸 수 있다',
];
                                                                                           // 페이지 → 조합 → 항목 번호
const store = ()         => JSON.parse(localStorage.getItem('a11y-manual') || '{}');
const pageKey = () => $('custom').value.trim() || $('target').value;
function loadManual() {
  const all = store(), rec = all[pageKey()]?.[$('combo').value] ?? {};
  const body = $('manual').tBodies[0]; body.replaceChildren();
  ITEMS.forEach((text, i) => {
    const tr = document.createElement('tr');
    cell(tr, i + 1, 'num');
    const th = cell(tr, text, null, 'th'); th.id = `item-${i}`;
    const sel = document.createElement('select');
    sel.setAttribute('aria-labelledby', `item-${i}`);
    for (const o of ['미확인', '통과', '실패', '해당 없음']) sel.append(new Option(o));
    sel.value = rec[i]?.v ?? '미확인';
    const note = document.createElement('input');
    note.size = 30; note.value = rec[i]?.note ?? '';
    note.setAttribute('aria-label', `${i + 1}번 메모`);
    const save = () => {
      const s = store();
      ((s[pageKey()] ??= {})[$('combo').value] ??= {})[i] = { v: sel.value, note: note.value };
      localStorage.setItem('a11y-manual', JSON.stringify(s));
    };
    sel.onchange = save; note.onchange = save;
    cell(tr, '').append(sel);
    cell(tr, '').append(note);
    body.append(tr);
  });
}
$('combo').onchange = loadManual;
$('target').onchange = loadManual;
$('custom').onchange = loadManual;
loadManual();

$('csv').onclick = () => {
  const esc = (v         ) => `"${String(v ?? '').replace(/"/g, '""')}"`;
  const rows = [['페이지', '조합', '번호', '확인할 것', '결과', '메모'].join(',')];
  for (const [page, combos] of Object.entries(store()))
    for (const [combo, items] of Object.entries(combos))
      for (const [i, r] of Object.entries(items)) rows.push([page, combo, +i + 1, ITEMS[+i], r.v, r.note].map(esc).join(','));
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob(['\uFEFF' + rows.join('\n')], { type: 'text/csv' }));
  a.download = `a11y-manual-${new Date().toISOString().slice(0, 10)}.csv`;
  a.click(); URL.revokeObjectURL(a.href);
};
