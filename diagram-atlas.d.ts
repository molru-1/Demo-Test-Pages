// 구성도 원본(*_원본/*.ts)에서 부르는 함수 4개. 실제 코드는 diagram-atlas의 scripts/build.mjs에 있다.
declare function atlas(config: { title: string; kicker: string; note: string; searchHint: string; files: Record<string, { id: string; path: string }> }): void;
declare function tree(outline: string): void;
declare function c(id: string, title: string, alias: string, content: { s: string; d: string; n?: string; rel?: string; f?: string; code?: string }): void;
declare function dia(id: string, layout: { rows: string[]; edges: string[]; groups?: string[]; steps?: string[]; legend?: Record<string, string> }): void;
