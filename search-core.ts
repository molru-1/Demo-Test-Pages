// 검색·RAG 테스트 페이지가 같이 쓰는 검색 함수 모음 (준우, 조사용)
import type { SearchData, Segment } from './sample-data.js';

export interface Doc extends Segment { title: string; text_for_index: string }
export interface Hit { id: string; score: number }
export type Embed = (texts: string[], kind: 'query' | 'passage') => Promise<number[][]>;
interface Api { baseUrl: string; key: string; model: string }

export const TF_CDN = 'https://cdn.jsdelivr.net/npm/@huggingface/transformers@3'; // shortcut: 3.x 최신을 받음, 결과가 버전마다 달라지면 고정

// ---------- 색인할 글 ----------
const KIND: Record<string, string> = { meta: '영상 정보', dialogue: '대사', sfx: '효과음', music: '음악', description: '장면 해설' };
export const kindName = (k: string) => KIND[k] ?? k;
export const fmtTime = (s: number) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

// 세그먼트마다 영상 제목을 앞에 붙여 색인해요. "드라마 21회 우는 장면"처럼 제목과 장면을 섞은 질문을 위해서예요.
export function buildDocs(data: Pick<SearchData, 'videos' | 'segments'>): Doc[] {
  const title = new Map(data.videos.map(v => [v.id, v.title]));
  return data.segments.map(s => ({
    ...s,
    title: title.get(s.video_id) ?? s.video_id,
    text_for_index: `${title.get(s.video_id) ?? ''} | ${s.speaker ? s.speaker + ': ' : ''}${s.text}`,
  }));
}

// ---------- BM25 ----------
// shortcut: nori 형태소 분석 대신 "공백 단어 + 글자 2-gram"으로 쪼갬. 실제 검색 엔진(OpenSearch nori 등)을 정하면 그걸로 비교할 것
export function tokenize(text: string) {
  const words = text.normalize('NFC').toLowerCase().replace(/[^\p{L}\p{N}\s]/gu, ' ').split(/\s+/).filter(Boolean);
  const out = [...words];
  for (const w of words) {
    const c = [...w];
    for (let i = 0; i < c.length - 1; i++) out.push('²' + c[i] + c[i + 1]);
  }
  return out;
}

export function buildBM25(docs: Doc[], k1 = 1.2, b = 0.75) {
  const tfs = docs.map(d => {
    const m = new Map<string, number>();
    for (const t of tokenize(d.text_for_index)) m.set(t, (m.get(t) || 0) + 1);
    return m;
  });
  const lens = tfs.map(m => [...m.values()].reduce((a, x) => a + x, 0));
  const avg = lens.reduce((a, x) => a + x, 0) / Math.max(docs.length, 1);
  const df = new Map<string, number>();
  for (const m of tfs) for (const t of m.keys()) df.set(t, (df.get(t) || 0) + 1);
  const N = docs.length;
  return (query: string): Hit[] => {
    const q = [...new Set(tokenize(query))];
    return docs.map((d, i) => {
      let s = 0;
      for (const t of q) {
        const f = tfs[i].get(t);
        if (!f) continue;
        const n = df.get(t)!;
        s += Math.log(1 + (N - n + 0.5) / (n + 0.5)) * f * (k1 + 1) / (f + k1 * (1 - b + b * lens[i] / avg));
      }
      return { id: d.id, score: s };
    }).filter(r => r.score > 0).sort((a, b2) => b2.score - a.score);
  };
}

// ---------- 벡터 ----------
// 정확 검색(전부 비교)이에요. HNSW는 이걸 빠르게 근사하는 색인이라, 여기 점수가 HNSW 정확도의 상한이에요.
export function cosine(a: number[], b: number[]) {
  let d = 0, na = 0, nb = 0;
  for (let i = 0; i < a.length; i++) { d += a[i] * b[i]; na += a[i] * a[i]; nb += b[i] * b[i]; }
  return d / (Math.sqrt(na * nb) || 1);
}
export const vectorSearch = (qv: number[], docs: Doc[], vecs: number[][]): Hit[] =>
  docs.map((d, i) => ({ id: d.id, score: cosine(qv, vecs[i]) })).sort((a, b) => b.score - a.score);

// ---------- RRF ----------
export function rrf(lists: { id: string }[][], k = 60): Hit[] {
  const m = new Map<string, number>();
  for (const list of lists) list.forEach((r, i) => m.set(r.id, (m.get(r.id) || 0) + 1 / (k + i + 1)));
  return [...m].map(([id, score]) => ({ id, score })).sort((a, b) => b.score - a.score);
}

// ---------- 임베딩 ----------
// transformers.js에서 쓰는 부분만 적은 타입
export interface Progress { status: string; file: string; progress: number }
type Extractor = (texts: string[], options: { pooling: string; normalize: boolean }) => Promise<{ tolist(): number[][] }>;

export async function makeBrowserEmbedder(modelId: string, onProgress: (message: string) => void = () => {}): Promise<Embed> {
  const tf = await import(TF_CDN);
  const ext: Extractor = await tf.pipeline('feature-extraction', modelId, {
    progress_callback: (p: Progress) => { if (p.status === 'progress') onProgress(`내려받는 중: ${p.file} ${Math.round(p.progress)}%`); },
  });
  const e5 = /e5/i.test(modelId); // e5 계열은 "query: " / "passage: " 접두어가 필요해요
  return async (texts, kind) => {
    const out = await ext(e5 ? texts.map(t => `${kind}: ${t}`) : texts, { pooling: 'mean', normalize: true });
    return out.tolist();
  };
}

// OpenAI 호환 /embeddings
export function makeApiEmbedder({ baseUrl, key, model }: Api) {
  return async (texts: string[]) => {
    const res = await fetch(`${baseUrl.replace(/\/$/, '')}/embeddings`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${key}` },
      body: JSON.stringify({ model, input: texts }),
    });
    if (!res.ok) throw new Error(`임베딩 HTTP ${res.status}: ${(await res.text()).slice(0, 200)}`);
    const json: { data: { index: number; embedding: number[] }[] } = await res.json();
    return json.data.sort((a, b) => a.index - b.index).map(d => d.embedding);
  };
}

// Cohere·Jina·Voyage 형식 /rerank → [{ index, score }]
interface Ranked { index: number; relevance_score: number }
export function makeApiReranker({ baseUrl, key, model }: Api) {
  return async (query: string, texts: string[]) => {
    const res = await fetch(`${baseUrl.replace(/\/$/, '')}/rerank`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${key}` },
      body: JSON.stringify({ model, query, documents: texts, top_n: texts.length }),
    });
    if (!res.ok) throw new Error(`리랭커 HTTP ${res.status}: ${(await res.text()).slice(0, 200)}`);
    const json: { results?: Ranked[]; data: Ranked[] } = await res.json();
    return (json.results ?? json.data).map(r => ({ index: r.index, score: r.relevance_score }));
  };
}

// ---------- 채점 ----------
// 첫 정답의 순위(1부터). 없으면 null
export function firstHitRank(ids: string[], query: { type: string; video?: string; segments?: string[] }, byId: Map<string, Doc>) {
  const ok = (id: string) => query.type === 'title' ? byId.get(id)?.video_id === query.video : query.segments?.includes(id);
  const i = ids.findIndex(ok);
  return i < 0 ? null : i + 1;
}

// ---------- 자체 점검 ----------
{
  const docs = buildDocs({
    videos: [{ id: 'a', title: '고래 다큐' }, { id: 'b', title: '요리 방송' }],
    segments: [{ id: 'a1', video_id: 'a', kind: 'description', text: '혹등고래가 꼬리를 듭니다' }, { id: 'b1', video_id: 'b', kind: 'dialogue', text: '김치를 넣어요' }],
  });
  const bm = buildBM25(docs);
  console.assert(bm('고래 장면')[0]?.id === 'a1', 'BM25: 고래 질문에 a1이 1등');
  console.assert(bm('축구').length === 0, 'BM25: 관계없는 질문은 결과 없음');
  console.assert(tokenize('A고래!').includes('²a고'), 'tokenize: 소문자 + 2-gram');
  const fused = rrf([[{ id: 'x' }, { id: 'y' }], [{ id: 'y' }, { id: 'z' }]]);
  console.assert(fused[0].id === 'y', 'RRF: 두 목록에 다 있는 y가 1등');
  console.assert(Math.abs(cosine([1, 0], [1, 0]) - 1) < 1e-9 && Math.abs(cosine([1, 0], [0, 1])) < 1e-9, 'cosine');
  const byId = new Map(docs.map(d => [d.id, d]));
  console.assert(firstHitRank(['b1', 'a1'], { type: 'title', video: 'a' }, byId) === 2, '채점: 영상 단위');
  console.assert(firstHitRank(['b1'], { type: 'scene', segments: ['a1'] }, byId) === null, '채점: 정답 없음');
}
