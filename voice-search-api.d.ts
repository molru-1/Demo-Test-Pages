// voice-search, voice-search-fix, voice-search-lite 서버(app.py)가 돌려주는 값의 모양
export interface Hit { rank: number; video_id: string; title: string; channel: string; score: number }
export interface SearchInfo {
  mode: string; reranked: boolean;
  bm25_ms: number; vector_ms: number; rerank_ms: number;
  bm25_ranks: Record<string, number>; vector_ranks: Record<string, number>; // 영상 id → 순위
}
export interface SearchReply { query: string; tokens: string[]; took_ms: number; results: Hit[]; backend: string; info: SearchInfo | null }
export interface Intent {
  text: string;
  type: 'command' | 'search' | 'mixed' | 'unknown';
  commands: { name: string; args: Record<string, unknown> }[];
  search: { query: string; inferable: boolean; strategy: 'search' | 'history' | 'llm'; then: 'play' | 'list'; slots: Record<string, unknown> } | null;
  needs_llm: boolean; reason: string; say: string;
  engine: string; took_ms: number; llm_enabled: boolean; llm_error: string | null;
}
export interface AgentReply {
  answer: string; error: string | null;
  took_ms: number; first_action_ms: number | null; llm_ms: number[];
  calls: [name: string, args: Record<string, unknown>][];
  results: Hit[] | null; playing: { video_id: string; title: string } | null;
}
export interface SttReply { text: string; engine: string; took_ms: number }
export interface Health { videos: number; backend: string; embed?: string; rerank?: string; stt_engine: string | null }
