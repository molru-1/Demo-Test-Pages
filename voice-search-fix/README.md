# voice-search: STT + 검색 서버 시제품

> **이 폴더는 `voice-search/`를 복제해 해결 방안 전체(STT 스레드, 기본 벡터 검색, 동시 검색 수 제한, DB 연결 풀, 질문 임베딩 캐시, 리랭커 늦게 불러오기, 색인 따로 만들기)를 적용한 판입니다.** 결과: [적용결과-1221.md](docs/적용결과-1221.md)

12/21 "STT → 간단 검색 시제품"용이에요. **HTML·TypeScript(마이크·화면) + Python FastAPI(STT·검색)**로 나눠 두어서, 나중에 규격만 맞추면 메인 저장소의 FastAPI에 그대로 붙일 수 있어요.

- **완료 기준:** 영상을 찾는 문장 3개가 올바른 영상을 1순위로 찾음 → `pytest`와 화면 4번이 확인해요.
- **데이터:** `data/videos.sample.json`은 **가짜 데이터**예요. 혜성 님 메타데이터 JSON(I1)을 받으면 교체해요. 메인에는 넣지 않아요.
- GitHub Pages에서는 동작하지 않아요(파이썬 서버가 필요해요). 내 컴퓨터에서 실행하세요.

## 문서 바로가기

| 문서 | 내용 |
| --- | --- |
| **[에이전트-세방식-비교-1222.md](docs/에이전트-세방식-비교-1222.md)** | **최신 요약:** 전부 LLM / 일반 규칙 / 현재의 정확도·지연시간·자원·가격, 모델 비교 |
| [에이전트-세방식-비교-11222.md](docs/에이전트-세방식-비교-11222.md) | 위 문서에 시험 방법과 말뜻을 더한 처음 보는 사람용 |
| [LLM전용-규칙혼합-비교-1222.md](docs/LLM전용-규칙혼합-비교-1222.md) | 위 요약의 자세한 측정값 전부 |
| [지연시간-개선-1222.md](docs/지연시간-개선-1222.md) | 먼저 검색과 게이트웨이 설정 시험 |
| [원본결과-1222/](docs/원본결과-1222) | 요청 1건을 1줄로 적은 원본: 동시 요청, 대화 시험, 모델 비교 |
| [에이전트측정-1222.md](docs/에이전트측정-1222.md) | 에이전트 첫 측정(전부 LLM), 동시 요청 |
| [진행정리-1221.md](docs/진행정리-1221.md) | 12/21까지 한 일, 모델·정확도·남은 일 |
| [테스트보고서-1221.md](docs/테스트보고서-1221.md) | 정확도·속도·자원·저장 공간·동시 요청 부하(T1~T10) |
| [문제보고서-1221.md](docs/문제보고서-1221.md) | 부하 테스트에서 찾은 문제 8개(P1~P8) |
| [해결방안-1221.md](docs/해결방안-1221.md) | 문제별 해결 방법·순서·확인 기준 |
| [적용결과-1221.md](docs/적용결과-1221.md) | 해결 방안 적용 전후 비교 |
| [동시성테스트-1222.md](docs/동시성테스트-1222.md) | 동시 검색 결과가 섞이지 않는지, 256명까지 속도, 동시 처리 수 고르기 |
| [eval_results.md](docs/eval_results.md) | 정확도 측정 기록 |

| 코드 | 내용 |
| --- | --- |
| [app.py](app.py) | API(`/api/search`·`/api/stt`·`/api/intent`·`/api/health`), 테스트 화면용 `/api/agent` |
| [core/hybrid.py](core/hybrid.py) | Postgres 하이브리드 검색, 연결 풀, 색인 상태 |
| [core/models.py](core/models.py) | 임베딩·리랭커 모델 |
| [agent.py](agent.py) | 음성 에이전트(규칙 → LLM) |
| [agent_rules.json](agent_rules.json) · [agent_rules.py](agent_rules.py) | LLM 없이 처리하는 말 · 계산이 필요한 규칙 |
| [core/command_rules.json](core/command_rules.json) · [core/intent.py](core/intent.py) | 볼륨·자막·배속·이동 같은 조작 명령으로 알아듣는 말 · 숫자 계산과 문장 나누기 |
| [agent_bench.py](agent_bench.py) | 에이전트 정확도·지연시간·동시 요청 재기 |
| [build_index.py](build_index.py) | 색인 만들기 |
| [load_test.py](load_test.py) | 동시 요청 부하 테스트 |
| [bench_search.py](bench_search.py) | 검색 1회 자원 |
| [eval.py](eval.py) | 정확도 재기 |
| [.env.example](.env.example) | 설정 예시 |

## 실행

```bash
cd voice-search
uv venv -p 3.12 .venv && uv pip install -p .venv -r requirements.txt
.venv/bin/uvicorn app:app --port 8000
```

Chrome·Safari에서 `http://localhost:8000`을 열어요. Python 3.12를 써요(3.15에는 `kiwipiepy` 설치 파일이 없을 수 있어요).

- **테스트:** `.venv/bin/python -m pytest -q`
- **다른 데이터로:** `VIDEOS_JSON=혜성님파일.json .venv/bin/uvicorn app:app`
- **서버 STT 켜기**(기본은 꺼짐, 비용이 드는 외부 API는 팀 일정 전에는 켜지 않아요):
  - 외부 API: `STT_ENGINE=openai STT_BASE_URL=… STT_API_KEY=… STT_MODEL=…`
  - 내 컴퓨터: `pip install faster-whisper` 후 `STT_ENGINE=faster-whisper STT_MODEL=base`

## 검색 DB: Postgres 하이브리드 (BM25 + 벡터 HNSW + RRF + 리랭커)

`.env`에 `DATABASE_URL`을 넣으면 메모리 BM25 대신 Postgres로 검색해요. 비우면 지금처럼 메모리 BM25예요.

```bash
docker compose up -d          # ParadeDB 이미지: Postgres 19 + pg_search(BM25) + pgvector, 127.0.0.1:5433
cp .env.example .env          # 모델·키·DB 주소는 여기서만 바꿔요 (.env는 git에 안 올라가요)
.venv/bin/python build_index.py   # 색인 만들기: 서버를 켜기 전에, 영상 목록·모델이 바뀔 때마다
.venv/bin/uvicorn app:app --port 8000
```

서버는 켜질 때 색인을 만들지 않고 상태만 봐요(`/api/health`의 `index`: `ok`·`stale`·`missing`). `stale`이면 예전 색인으로 검색하고, `missing`이면 검색이 503이에요. 혼자 개발할 때 켜면서 만들려면 `INDEX_ON_START=1`.

| 단계 | 쓰는 것 | 비고 |
|---|---|---|
| BM25 | ParadeDB `pg_search`, 토크나이저 `pdb.lindera(korean)` | nori는 Elasticsearch 전용이라 Postgres에는 없어요. Lindera ko-dic은 nori와 같은 mecab-ko-dic 계열 사전이에요. 질문은 먼저 kiwi로 조사·명령 말을 거른 뒤 넣어요. 제목 ×3, 채널·태그 ×2 가중치 |
| 벡터 | `pgvector` HNSW (코사인) | 임베딩 모델은 `EMBED_PROVIDER` |
| 합치기 | RRF (k=60) | 각 단계 상위 20개 |
| 리랭커 | `RERANK_PROVIDER` | RRF 상위 20개를 다시 정렬 |

**모델 바꾸기** (`.env`):
| 설정 | `api` | `local` | `off` |
|---|---|---|---|
| `EMBED_PROVIDER` | OpenAI 호환 `/embeddings` (`EMBED_BASE_URL`, `EMBED_API_KEY`, `EMBED_MODEL`) | sentence-transformers (예: `BAAI/bge-m3`) | 벡터 검색 끔 |
| `RERANK_PROVIDER` | Jina·Cohere 형식 `/rerank` (`RERANK_BASE_URL`, `RERANK_API_KEY`, `RERANK_MODEL`) | CrossEncoder (예: `BAAI/bge-reranker-v2-m3`) | 리랭커 끔 |

- 로컬 모델은 `uv pip install -p .venv -r requirements-local.txt`를 먼저 해요. 처음 실행할 때 모델 파일을 내려받아요(아래 표).

**로컬 모델 조합** (12/21 이 Mac(M5, 32GB)에서 확인, 질문 7개 기준)
| 조합 | 설정 | 내려받기 | 결과 |
|---|---|---|---|
| 기본(Mac GPU) | `EMBED_MODEL=jinaai/jina-embeddings-v4` `EMBED_DIM=1024`, `RERANK_MODEL=BAAI/bge-reranker-v2-m3` | 약 7.3GB + 2.3GB | 하이브리드+리랭커 7/7. 벡터 약 120ms, 리랭크 약 100ms |
| 가벼운(글카 없이 CPU) | `MODEL_DEVICE=cpu`, `EMBED_MODEL=intfloat/multilingual-e5-small`, `RERANK_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | 약 0.5GB + 0.5GB | 하이브리드 7/7, 리랭커를 켜면 6/7(작은 리랭커가 "바다 소리"를 2위로 내림). 벡터 약 10ms, 리랭크 약 30ms |

- **jina v4는 버전을 꼭 맞춰요.** transformers 4.52.4 + peft 0.15.2(`requirements-local.txt`). 새 버전(transformers 5.x, peft 0.22)에서는 작업별 어댑터를 못 읽는데 오류 없이 돌아가서, 결과만 엉망이 돼요(7개 중 0개).
- **라이선스:** jina-embeddings-v4는 비상업(Qwen Research License / CC BY-NC 4.0). bge-reranker-v2-m3(Apache-2.0)와 e5-small(MIT), mmarco 리랭커는 상업 이용도 돼요. 실제 서비스에 쓰려면 팀에서 확인이 필요해요.
- pgvector HNSW는 2000차원까지라 jina v4(2048차원)는 `EMBED_DIM=1024`로 줄여요(Matryoshka).
- 영상 목록이나 임베딩 모델이 바뀔 때만 다시 색인해요. API 임베딩 비용을 아끼려는 것이에요.
- 화면 위쪽 "검색 방식"에서 BM25만 / 벡터만 / 하이브리드, 리랭커 켬·끔을 골라 비교할 수 있어요. 결과마다 BM25·벡터 순위가 나와요.
- 끄기: `docker compose down` (데이터까지 지우려면 `-v`)

## 명령·검색 판단 (`POST /api/intent`)

말한 문장을 검색 전에 먼저 판단해요([core/intent.py](core/intent.py)). 조작 명령으로 알아듣는 말은 [`core/command_rules.json`](core/command_rules.json)에서 고치고, 고친 뒤 `pytest tests/test_intent.py`로 확인해요. **규칙이 먼저**(0.2ms 안팎, 무료)이고, 규칙으로 안 될 때만 LLM([core/llm.py](core/llm.py), 기본 꺼짐)을 불러요.

| 말 | 판단 | 결과 |
|---|---|---|
| 볼륨 올리고 10초 뒤로 가 줘 | 명령 | `volume +1` → `seek -10` · "볼륨을 올리고, 10초 뒤로 갑니다." |
| 10초 앞으로 10초 더 앞으로 | 명령(합침) | `seek +20` |
| 해설 켜고 해설 꺼 | 명령(정리) | `description off` (같은 대상은 마지막 것만) |
| 저택의 비밀 이십일 회 틀어줘 | 검색, **유추 가능** | 검색어 "저택의 비밀 21회", 회차 21, 1위 바로 재생 |
| 소리 줄이고 닥터 하늘 이 회 틀어 줘 | 명령 + 검색 | `volume -1` 뒤 "닥터 하늘 2회" 검색·재생 |
| 저번에 보던 거 이어서 틀어줘 | 검색, 유추 불가 | 시청 기록에서 최근 영상(LLM 필요 없음) |
| 그 뭐냐 저번에 보던 거 | 검색, **유추 불가** | **LLM 필요**(시청 기록 제목을 같이 넘김) |
| 볼륨 / 음 그러니까 좀 | 덜 끝남·모름 | LLM 필요 |

- 요청: `{"text": "...", "history": ["최근 본 제목", ...], "use_llm": true}`
- 응답: `type`(command·search·mixed·unknown), `commands[]`(name, args), `search`(query, inferable, strategy: search·history·llm, then: play·list, slots: series·episode·live·history), `needs_llm`, `reason`, `say`(낭독기 알림 문장), `engine`(rules·llm)
- 회차: 21회·21화·이십일 회·스물한 번째·첫 회 → 숫자로 바꾸고 검색어를 "○○ 21회"로 정리해요. 검색은 I1의 `series_title`과 `episode`를 비교해 그 회차만 내고, 없는 회차면 빈 결과예요.
- 명령: 재생, 멈춤, 탐색(초·분), 볼륨, 음소거, 해설·자막·전체 화면 켜기/끄기, 속도(1.5배속·빠르게), N번째 결과, 다음·이전 영상, 결과 다시 읽기, 도움말
- LLM 켜기(`.env`): `LLM_PROVIDER=api`, `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` (OpenAI 호환 `/chat/completions`). 비용이 드니 팀 일정 전에는 켜지 마세요.
- 에이전트 시험([agent.py](agent.py)): LLM이 검색·시청 기록·재생·조작 도구를 스스로 골라 써요. "십 초 뒤로"나 "저택의 비밀 21회 틀어줘"처럼 뜻이 하나뿐인 말은 LLM 없이 바로 해요. 알아듣는 말과 답은 [`agent_rules.json`](agent_rules.json)에서 고치고, 고친 뒤 `pytest tests/test_agent_rules.py`로 확인해요. 영상을 찾는 말은 검색을 먼저 해서 LLM에 같이 보내요([지연시간](docs/지연시간-개선-1222.md)). 서버를 켠 뒤 `.venv/bin/python agent.py "요가 영상 틀어줘"`, 채점은 `--eval`. 주소·키·모델은 위 `LLM_*` 설정을 같이 쓰고(`LLM_PROVIDER`는 보지 않아요), `LLM_MODEL=다른모델 .venv/bin/python agent.py …`처럼 한 번만 바꿀 수도 있어요. 시청 기록과 플레이어는 가짜예요.
- 시험: `tests/test_intent.py` (36개)

## 정확도 재기

```bash
.venv/bin/python eval.py --preset jina    # 또는 light, env(.env 그대로)
```

시험지 `data/eval_questions.sample.json`(질문·정답·종류)로 메모리 BM25, Postgres BM25, 벡터, 하이브리드, 하이브리드+리랭커를 한 번에 비교해요. top1·top3·MRR, 질문 종류별(키워드·회차·뜻·STT 오류) 정확도, 맞는 영상이 없을 때 결과가 비는지, 평균·p95 시간이 나와요. 12/21 결과는 [eval_results.md](docs/eval_results.md)에 있어요.

**검색 1회 자원:** `bench_search.py --preset light --videos <파일>`은 서버처럼 띄워 둔 상태에서 검색 1회의 응답 시간, 파이썬 CPU, DB CPU, 메모리를 재요. 결과는 [테스트보고서-1221.md](docs/테스트보고서-1221.md)에 있어요.

**결과 없음 기준선:** `SEARCH_MIN_SIM`(0~1)을 넣으면 질문과 영상의 벡터 유사도가 그보다 낮은 결과를 뺍니다. 모델마다 값이 달라서 `eval.py --preset light --sims`로 정답·답 없는 질문의 유사도를 보고 정해요. e5-small은 0.82, jina v4는 0.60(가짜 영상 60개 기준). BM25만 쓸 때는 적용되지 않아요.

## 구조

| 파일 | 하는 일 | 메인에 가져갈지 |
|---|---|---|
| `core/search.py` | 한국어 형태소 분석(kiwipiepy) + BM25. 명령 말("틀어줘")은 빼고 검색, 제목·채널에 가중치 | **가져감** |
| `core/hybrid.py` | Postgres 하이브리드 검색(BM25 + HNSW → RRF → 리랭커), 색인 만들기 | **가져감**(검색 DB가 Postgres로 정해지면) |
| `core/models.py` | 임베딩·리랭커 모델 고르기(api / local / off) | **가져감** |
| `build_index.py` | 색인 만들기(서버와 따로 돌림) | **가져감**(배포 절차에 넣음) |
| `docker-compose.yml`, `.env.example` | 시험용 DB와 설정 예시 | 안 가져감(메인 compose에 합침) |
| `core/stt.py` | 서버 STT(OpenAI 호환 / faster-whisper), 환경 변수로 선택 | **가져감**(예비 경로) |
| `app.py` 위쪽 | API 규격(pydantic)과 `router` | **가져감** |
| `app.py` 아래쪽 | 테스트 화면 제공, 샘플 데이터 읽기, 음성 에이전트 연결(`/api/agent`, 재생·구독 등은 가짜) | 안 가져감 |
| `index.html`, `index.ts` | 테스트 화면: Web Speech 또는 녹음 → 음성 에이전트(규칙 → LLM) 또는 이전 방식(판단 → 검색) → 결과, 완료 기준 확인, 기록 | 안 가져감(React로 다시 만듦) |
| `tests/test_search.py` | 문장 3개 1순위, 겹치는 말 없음, 빈 검색어, STT 꺼짐 | 가져감 |

## API 규격 (메인과 맞출 부분)

| 경로 | 요청 | 응답 |
|---|---|---|
| `POST /api/search` | `{"q": "집밥연구소 김장 영상 틀어줘", "k": 5}` (q 1~200자, k 1~20). 선택: `"mode"` (기본 `vector`, 비교용 `hybrid`·`bm25`), `"rerank"` (기본 `false`) | `{"query", "tokens": [...], "took_ms", "results": [{"rank", "video_id", "title", "channel", "score"}], "backend", "info"}`. 몰리면 503 + `Retry-After: 2` + 안내 문장(`SEARCH_MAX_CONCURRENT`, `SEARCH_QUEUE_TIMEOUT`) |
| `POST /api/stt` | `multipart/form-data`, `file` = 음성(webm/ogg/m4a, 10MB 이하) | `{"text", "engine", "took_ms"}` |
| `GET /api/health` | - | `{"ok", "videos", "stt_engine", "backend", "embed", "rerank"}` |

오류: 빈 검색어 422, 색인 없음 503, 서버 STT 꺼짐 503, 외부 STT 실패 502, 파일 비었음 400, 너무 큼 413.
`score`는 방식마다 범위가 달라요(BM25 0~십몇, RRF 0.0x, 리랭커 모델마다 다름). 화면은 순서만 쓰세요. `info`는 디버그용이에요.
겹치는 말이 하나도 없으면 `results`가 빈 목록이에요(화면은 "찾지 못했습니다").

## 메인에 넣을 때

1. `core/`와 `app.py`의 규격·`router` 부분을 메인 backend로 옮겨요.
2. 메인 앱에서 `app.include_router(router)`.
3. 영상 목록은 샘플 JSON 대신 DB(I1 형식)에서 읽어 `set_index(videos)`로 넘겨요. I1 초안(`docs/interfaces/video-metadata.md`, PR #22) 그대로 넘기면 `from_i1()`이 `channel.name`, `series_title`, `episode`를 꺼내고, `category`를 태그와 함께 찾고, `published`가 아닌 영상을 빼요. 공개 상태가 바뀌면 `build_index.py`를 다시 돌려야 검색에 반영돼요.
4. 화면은 React에서 같은 API를 불러요. Web Speech는 브라우저에서 그대로 써요.
5. 키워드 검색은 검색 DB(pgvector 등)가 정해지면 DB 쪽으로 옮길 수 있어요. API 규격은 그대로 둬요.

## 아직 안 한 것
- 혜성 님 실제 데이터로 시험지·기준선 다시 정하기, LLM 답변 생성, 시청 기록 검색, 메인 DB 연결
- 실제 마이크로 Web Speech·서버 STT를 끝까지 말해 본 것(앱 안 브라우저는 마이크가 막혀 있어요)
