# 팀 레포에 넣을 코드

팀 레포에 넣을 모양으로 줄인 검색과 마이크 코드예요. 팀 레포에는 아직 넣지 않았어요. 서버 코드는 Python, 화면 코드는 TypeScript예요.

| 파일 | 팀 레포에서 갈 곳 |
|---|---|
| `search.md` | `docs/interfaces/search.md` (1번 PR) |
| `e5_small.py`, `index.py`, `router.py`, `schema.sql` | `backend/src/modules/search/` (2번 PR) |
| `test_search.py` | `backend/tests/` (2번 PR) |
| `Dockerfile` | `backend/Dockerfile` (2번 PR) |
| `listen.ts` | `frontend/src/features/voice/listen.ts` (4번 PR) |

`backend/requirements.txt`에는 `numpy==2.5.5`, `sentencepiece==0.2.3`을 **맨 위에** 넣어요. 맨 아래에 넣으면 다른 사람이 패키지를 더할 때 충돌해요.

## 확인한 것 (12/24)

- 팀 `dev`([160번](https://github.com/stereokkh/jungle-final-project/pull/160)과 [161번](https://github.com/stereokkh/jungle-final-project/pull/161)이 합쳐진 상태)에 붙여서 팀 시험 37개와 검색 시험 9개가 모두 통과했어요.
- 가짜 영상 1,500개와 질문 283개로 쟀을 때 251개를 맞혔고, 서버 메모리는 219MB였어요.
- 서버의 앱 계정(`audivia_app`)으로 검색이 돼요. `search_vectors` 표가 없으면 검색만 503이고 다른 API는 정상이에요.
- `listen.ts`는 [샘플의 listen.ts](../stt-lite/listen.ts)에서 비교용 기본 방식과 영상 소리 줄이기를 뺀 것이에요. 가짜 인식기로 만든 17가지 상황 중 16가지에서 샘플과 똑같이 움직였고, 크롬에서 녹음 6개로 들은 글자도 같았어요. 다른 1가지는 음성 인식이 없는 브라우저예요. 이때 마이크 허락을 묻지 않고 바로 끝내요.

## 넣을 때 알아 둘 것

- 표를 만들려면 `infra/connect-db.sh`를 다시 실행해야 해요. 그때 DB 비밀번호가 바뀌어서, 다시 배포할 때까지 DB를 쓰는 API가 500을 내요. 배포 바로 전에 실행해요.
- 모델 파일(476MB)은 이미지를 만들 때 Hugging Face에서 받아요. PR 검사 때마다 받게 돼요.
- `listen.ts`에는 영상 소리를 줄이는 부분이 없어요. 마이크 창이 열려 있는 동안 시청 화면이 영상을 멈춰요.
- 파이어폭스는 한국어 음성 인식이 없어요. `available()`로 먼저 물어보고 녹음을 서버로 보내야 해요. 지금은 [시험 화면](../voice-search-lite/index.ts)에만 있어요.
- 아직 없는 것: 회차 인식(#87)
