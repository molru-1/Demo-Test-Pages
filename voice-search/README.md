# voice-search: STT + 검색 서버 시제품

12/21 "STT → 간단 검색 시제품"용이에요. **HTML(마이크·화면) + Python FastAPI(STT·검색)**로 나눠 두어서, 나중에 규격만 맞추면 메인 저장소의 FastAPI에 그대로 붙일 수 있어요.

- **완료 기준:** 영상을 찾는 문장 3개가 올바른 영상을 1순위로 찾음 → `pytest`와 화면 4번이 확인해요.
- **데이터:** `data/videos.sample.json`은 **가짜 데이터**예요. 혜성 님 메타데이터 JSON(I1)을 받으면 교체해요. 메인에는 넣지 않아요.
- GitHub Pages에서는 동작하지 않아요(파이썬 서버가 필요해요). 내 컴퓨터에서 실행하세요.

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

## 구조

| 파일 | 하는 일 | 메인에 가져갈지 |
|---|---|---|
| `core/search.py` | 한국어 형태소 분석(kiwipiepy) + BM25. 명령 말("틀어줘")은 빼고 검색, 제목·채널에 가중치 | **가져감** |
| `core/stt.py` | 서버 STT(OpenAI 호환 / faster-whisper), 환경 변수로 선택 | **가져감**(예비 경로) |
| `app.py` 위쪽 | API 규격(pydantic)과 `router` | **가져감** |
| `app.py` 아래쪽 | 테스트 화면 제공, 샘플 데이터 읽기 | 안 가져감 |
| `index.html` | 테스트 화면: Web Speech 또는 녹음 → 서버 → 결과, 완료 기준 확인, 기록 | 안 가져감(React로 다시 만듦) |
| `tests/test_search.py` | 문장 3개 1순위, 겹치는 말 없음, 빈 검색어, STT 꺼짐 | 가져감 |

## API 규격 (메인과 맞출 부분)

| 경로 | 요청 | 응답 |
|---|---|---|
| `POST /api/search` | `{"q": "집밥연구소 김장 영상 틀어줘", "k": 5}` (q 1~200자, k 1~20) | `{"query", "tokens": [...], "took_ms", "results": [{"rank", "video_id", "title", "channel", "score"}]}` |
| `POST /api/stt` | `multipart/form-data`, `file` = 음성(webm/ogg/m4a, 10MB 이하) | `{"text", "engine", "took_ms"}` |
| `GET /api/health` | - | `{"ok", "videos", "stt_engine"}` |

오류: 빈 검색어 422, 색인 없음 503, 서버 STT 꺼짐 503, 외부 STT 실패 502, 파일 비었음 400, 너무 큼 413.
겹치는 말이 하나도 없으면 `results`가 빈 목록이에요(화면은 "찾지 못했습니다").

## 메인에 넣을 때

1. `core/`와 `app.py`의 규격·`router` 부분을 메인 backend로 옮겨요.
2. 메인 앱에서 `app.include_router(router)`.
3. 영상 목록은 샘플 JSON 대신 DB(I1 형식)에서 읽어 `set_index(videos)`로 넘겨요. 필드 이름(`video_id`, `title`, `channel`, `description`, `tags`)은 I1에 맞춰 바꿔요.
4. 화면은 React에서 같은 API를 불러요. Web Speech는 브라우저에서 그대로 써요.
5. 키워드 검색은 검색 DB(pgvector 등)가 정해지면 DB 쪽으로 옮길 수 있어요. API 규격은 그대로 둬요.

## 아직 안 한 것
- 임베딩·LLM(12/22 자연어 검색 v0), 회차 인식("이십일 회" → 21, 12/28), 시청 기록 검색, DB 연결
- 실제 마이크로 Web Speech·서버 STT를 끝까지 말해 본 것(앱 안 브라우저는 마이크가 막혀 있어요)
