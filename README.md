# Demo-Test-Pages: 나만무 준우 파트 조사·테스트 모음

음성 인터페이스(STT·음성 명령), 자연어 검색(RAG), 스크린 리더 대응을 정하려고 만든 조사 자료와 테스트 페이지예요. 서비스 코드가 아니라서 팀 레포에는 넣지 않아요.

- 작성: 준우 · 2026-12-19 (12-21 기획 초안·와이어프레임 v0.7 기준으로 갱신)
- 페이지는 설치 없이 브라우저에서 바로 열려요(GitHub Pages). main에 푸시하면 1분쯤 뒤 반영돼요.

## 바로가기

**12/23 작업 정리:** [작업정리-1223.md](작업정리-1223.md) (가벼운 검색 서버, 음성 인식 샘플, 명령 규칙 JSON)

**12/22 작업 정리:** [작업정리-1222.md](작업정리-1222.md) (I1 형식 맞추기, 동시성 테스트, 자연어 검색 v0)

**측정 결과:** [에이전트 세 방식 비교](voice-search-fix/docs/에이전트-세방식-비교-1222.md) (정확도, 지연시간, 자원, 가격, 모델) · [검색·동시 요청 측정값](측정값-1222.md)

**12/21 작업 정리:** [작업정리-1221.md](작업정리-1221.md) (음성 검색 서버 시제품, 측정, 부하 문제 수정과 보고서)

### 테스트 페이지
| 페이지 | 하는 일 |
|---|---|
| [STT 테스트](https://molru-1.github.io/Demo-Test-Pages/stt-test.html) | Web Speech(서버·기기 안)·브라우저 Whisper·서버 STT의 정확도(CER)·지연·RTF 비교 |
| [가벼운 음성 인식 샘플](https://molru-1.github.io/Demo-Test-Pages/stt-lite/) | Web Speech를 더 정확하게 켜는 방법과 브라우저 기본 방식 비교. [정리 문서](stt-lite/README.md) |
| [작은 검색 엔진](voice-search-tiny/README.md) (내 컴퓨터에서 실행) | 오타에 강하고 메모리 194MB로 도는 검색. 회차 → 글자 → 뜻 순서로 찾음 |
| [검색 알고리즘 테스트](https://molru-1.github.io/Demo-Test-Pages/search-test.html) | BM25·벡터·하이브리드(RRF)·리랭커의 Hit@k·MRR·지연 비교 |
| [RAG 테스트](https://molru-1.github.io/Demo-Test-Pages/rag-test.html) | 키·Base URL·모델을 골라 답변의 출처 정확도, "찾지 못했습니다" 처리, 지연·토큰 측정 |
| [접근성 테스트](https://molru-1.github.io/Demo-Test-Pages/a11y-test.html) | axe 자동 검사, 제목·랜드마크·Tab 순서 보기, 스크린 리더 직접 확인 기록 |

### 와이어프레임 Demo (모양만, 기능 없음)
> **주의: 와이어프레임 v0.2 기준이에요.** 지금 기획(v0.7, 동영상 플랫폼·시각/청각 지원 켬 화면)과 화면 구성이 달라요. 최신 화면은 팀 Figma를 보세요.

| [1. 체험 계정 시작](https://molru-1.github.io/Demo-Test-Pages/Demo/index.html) | [2. 홈](https://molru-1.github.io/Demo-Test-Pages/Demo/home.html) | [3. 검색 결과](https://molru-1.github.io/Demo-Test-Pages/Demo/search.html) | [4. 재생](https://molru-1.github.io/Demo-Test-Pages/Demo/play.html) | [5. 라이브](https://molru-1.github.io/Demo-Test-Pages/Demo/live.html) | [6. 설정](https://molru-1.github.io/Demo-Test-Pages/Demo/settings.html) |
|---|---|---|---|---|---|

### 문서
| 문서 | 내용 |
|---|---|
| [브라우저·스크린 리더 비교](BROWSER_SCREEN_READER.md) | Chrome·Safari·Firefox, VoiceOver·NVDA·TalkBack의 기능과 단점, 우리 서비스에 적용할 것 |
| [스크린 리더 사용 안내](SCREEN_READER_GUIDE.md) | 처음 쓰는 팀원용: 켜는 법, 단축키·제스처, 10분 실습 |
| [영상 플랫폼 접근성 디자인 가이드](docs/video_platform_accessibility_guide.md) | 참고 자료: WCAG 2.2 AA 기준 시각·청각장애 대응, 플레이어·페이지 구조, AI 자동화, 벤치마킹, 우선순위·체크리스트 |

### 기획 자료
- [나만무 기획 초안 (12/21 제출본)](https://claude.ai/artifact/GZKbaZe3DBYAHcBCwhAHec)
- 와이어프레임 v0.7: 팀 Figma(링크는 팀 채널에 있어요)

### 준우 파트 성공 지표와 재는 도구
| 지표 | 목표(기획 초안) | 측정(기준선 → 최종) | 재는 곳 |
|---|---|---|---|
| M3 자연어 검색 정답률 | 평가 질문 30문항, 1순위 80%·3순위 안 90% 이상 | 1/2 → 1/11 | [검색 테스트](https://molru-1.github.io/Demo-Test-Pages/search-test.html) (지금은 가짜 질문 23개, 실제 데이터 받으면 30문항으로) |
| M9 음성 인식 정확도 | 문자 오류율(CER) 10% 이하 | 12/28 → 1/11 | [STT 테스트](https://molru-1.github.io/Demo-Test-Pages/stt-test.html) |
| M10 음성 명령 응답 시간 | 중앙값 2초, p95 3초 이하 | 1/2 → 1/11 | STT 테스트의 "지연"은 인식까지만 잼. 명령 실행까지는 실제 서비스에서 잼 |
| M11 접근성 | 핵심 흐름 3개를 키보드·스크린 리더로 완료, 자동 검사 심각 오류 0개 | 12/31 → 1/11 | [접근성 테스트](https://molru-1.github.io/Demo-Test-Pages/a11y-test.html) |

## 찾은 문제와 해결
- 인식을 잘 못함 → 볼륨 증폭 기능과 간단한 잡음 제거 기능을 넣는다.
  - 12/23에 재 보니 증폭(마이크 자동 음량)은 도움이 됐고, 잡음 제거는 켜면 더 틀려서 뺐어요. [정리 문서](stt-lite/README.md)

## 내 컴퓨터에서 실행

고친 파일을 시험할 때만 서버를 띄우면 돼요. 파일을 더블클릭해서(`file://`) 열면 버튼이 동작하지 않아요.

```bash
git clone https://github.com/molru-1/Demo-Test-Pages.git
cd Demo-Test-Pages && python3 -m http.server 8000
```

Chrome·Safari·Firefox에서 `http://localhost:8000/<파일>`을 열어요(예: `http://localhost:8000/stt-test.html`, `http://localhost:8000/Demo/`).

- 마이크는 `localhost`나 `https` 주소에서만 열려요. 휴대폰에서는 위 Pages 주소를 쓰세요.
- **Claude 앱 안 브라우저는 마이크를 막아요.** 녹음은 Chrome·Safari·Firefox에서 하세요.

### 코드를 고칠 때

화면 코드는 TypeScript(`.ts`)로 써요. 브라우저는 `.ts`를 읽지 못해서, `.ts`에서 만든 `.js`를 옆에 같이 올려요. **고칠 때는 `.ts`를 고치고 아래 명령을 돌려요. `.js`는 직접 고치지 않아요.** Node 22.18 이상이면 되고 설치할 것은 없어요.

```bash
node build.ts
```

- 이 명령은 타입이 맞는지 보지 않아요. 타입이 틀린 곳은 VS Code에서 그 파일을 열면 빨간 줄로 보여요.
- 구성도 원본(`*_원본/*.ts`)을 고쳤으면 `node build.ts <diagram-atlas 폴더>`로 돌려요. 구성도 HTML 3개도 다시 만들어요.

## 파일 구성

| 파일 | 하는 일 |
|---|---|
| stt-test.html | STT 테스트 |
| voice-search-lite/ | **(최신)** 자원을 줄이고 검색 속도와 정확도를 높인 서버 시제품. [바꾼 것과 측정값](voice-search-lite/README.md) |
| voice-search-fix/ | 가벼운 버전의 원본. STT + 검색 + 음성 에이전트 파이썬 서버 시제품(FastAPI + HTML). 내 컴퓨터에서 실행, [사용법](voice-search-fix/README.md), 보고서는 `docs/` |
| voice-search/ | 12/21 부하 문제를 고치기 전의 옛 버전. 비교용이라 기능은 바꾸지 않음. `.venv`와 `data/external`은 최신 폴더도 함께 씀 |
| search-test.html · rag-test.html · a11y-test.html | 검색·RAG·접근성 테스트 |
| search-core.ts | BM25, 벡터, RRF, 채점 함수(검색·RAG 페이지가 같이 씀) |
| sample-data.ts | 검색·RAG용 **가짜 데이터**. 혜성·건호·정혁 님 결과물 받으면 교체 |
| stt-lite/ | 가벼운 음성 인식 샘플, 측정 정리, 구성도. 듣는 코드(listen.ts)는 voice-search-lite 화면도 같이 써요 |
| team-search/ | 팀 레포에 넣을 모양으로 줄인 검색·마이크 코드. 아직 넣지 않음, [설명](team-search/README.md) |
| rag_v0/ | 자연어 검색 v0. 실제 영상 정보 157개로 10문항을 시험한 [결과](rag_v0/README.md) |
| api-test/ | 팀 서버에 만들 검색·음성 API의 시험. 팀 레포의 `backend/tests/`에 넣어 돌려요 |
| build.ts | `.ts`에서 브라우저가 읽을 `.js` 12개를 만듦 |
| tsconfig.json · browser.d.ts · voice-search-api.d.ts · diagram-atlas.d.ts | VS Code가 타입을 검사할 때 읽는 설정과 타입 정의 |
| file-warn.ts | 파일을 더블클릭해서 열면 빨간 안내를 보여 줌 |
| research.css | 테스트 페이지 공통 스타일 |
| Demo/ | 와이어프레임 6개 화면(HTML/CSS, v0.2 기준) |
| docs/ | 참고 자료 |
| .gitignore | 맥이 만드는 `.DS_Store`와 `.env` 복사본 제외 |

## STT 테스트 사용법

### 1. 브라우저별로 되는 것

| 브라우저 | Web Speech | Whisper(브라우저 안) | 서버 STT |
|---|---|---|---|
| Chrome·Edge | ✅ 기본은 Google 서버, 139+는 기기 안 인식 선택 가능 | ✅ WebGPU 있으면 빠름 | ✅ |
| Safari | ✅ 14.1+, Apple 엔진(기기 안 인식 선택 없음) | ✅ | ✅ |
| Firefox 데스크톱 | ✅ 160+, 기기 안 인식 선택 가능. 160 미만이면 페이지가 Whisper를 자동으로 켜 줌 | ✅ (WASM) | ✅ |
| Firefox 안드로이드 | ❌ 지원 안 함 | ✅ (WASM) | ✅ |
| Claude 앱 안 브라우저 | ❌ 마이크 막힘 | ❌ 마이크 막힘 | ❌ 마이크 막힘 |

### 2. 측정 순서

1. **환경 확인 (페이지 1번 영역):** 브라우저, Web Speech 지원, WebGPU 여부를 봐요.
2. **엔진 고르기 (2번 영역):** 여러 개를 같이 켜면 같은 녹음으로 동시에 재요.
   - **Web Speech:** 그냥 켜 두면 돼요. "후보 개수"가 2 이상이면 "후보 최선 CER"도 기록해요.
     - **기기 안에서만 인식(processLocally)**을 켜면 음성이 서버로 가지 않아요(Chrome 139+, Firefox 160+). 먼저 **"기기 안 인식 언어 확인·설치"**로 `ko-KR`이 되는지 확인하세요. 서버 인식과 기기 안 인식의 정확도·지연을 비교하는 게 중요해요.
   - **Whisper:** 모델(tiny → large-v3-turbo), 실행 장치, 정밀도를 고르고 **"모델 불러오기"**를 먼저 눌러요. 처음에는 내려받느라 오래 걸리고, 다음부터는 캐시를 써요.
   - **서버 STT:** 주소(예: `http://localhost:8001/v1/audio/transcriptions`)와 모델 이름을 적어요. OpenAI 호환 형식이어야 하고, 서버가 CORS를 허용해야 해요.
3. **문장 준비 (3번 영역):** 정답 문장 목록을 한 줄에 하나씩 적어요. 기본으로 명령어·제목 15개가 들어 있어요.
4. **환경 메모:** "조용한 방, 맥북 내장 마이크"처럼 적어 두면 CSV에 같이 남아요.
5. **녹음:** "녹음 시작" → 큰 글씨 문장을 말하기 → "녹음 끝 (측정)". 처음 한 번은 마이크 허용 창이 떠요.
   - "측정 뒤 다음 문장으로 넘어가기"가 켜져 있으면 자동으로 다음 문장이 나와요.
   - **"마지막 녹음을 Whisper·서버로 다시 돌리기"**: 다른 모델을 불러온 뒤 같은 녹음으로 다시 재요(Web Speech는 녹음 파일을 못 받아서 제외).
6. **결과 보기:** 4번 요약표(엔진·브라우저별 평균)와 5번 전체 기록을 봐요.
7. **저장:** "CSV로 내보내기". 기록은 이 브라우저에 남아 있다가 "기록 지우기"를 누르면 지워져요.

### 3. 지표 뜻

| 지표 | 뜻 | 좋은 값 |
|---|---|---|
| CER | 글자 오류율 = 편집 거리 ÷ 정답 글자 수. 띄어쓰기·문장부호는 빼고 계산 | 낮을수록 좋음 |
| 정확히 일치 | 띄어쓰기·문장부호를 뺀 뒤 정답과 완전히 같은 비율 | 높을수록 좋음 |
| 지연 | "녹음 끝"을 누른 순간 → 최종 글자가 나온 순간. Web Speech가 말하는 도중에 이미 끝냈으면 0 | 명령 1초 이내 목표 |
| 첫 결과 | Web Speech만. 녹음 시작 → 첫 중간 결과 | 낮을수록 좋음 |
| RTF | 처리 시간 ÷ 녹음 길이. 1보다 작으면 실시간보다 빠름 | 1 미만 |

"21회"와 "이십일 회"는 다른 글자로 세요. 숫자 후처리 전 상태를 보려는 것이에요.

### 4. 추천 테스트 계획

| 조건 | 조합 |
|---|---|
| 사람 | 2~3명 |
| 장소 | 조용한 곳 / 시끄러운 곳 |
| 브라우저 | Chrome / Safari / Firefox 데스크톱 160+ |
| Web Speech 방식 | 서버 인식 / 기기 안 인식(Chrome·Firefox만) |
| 엔진 | Web Speech + Whisper base 동시 → 같은 녹음으로 small, large-v3-turbo 다시 돌리기 |

브라우저마다 CSV를 내보내서 모으면 4주차 서버 Whisper 비교 때 기준값으로 써요.

### 5. 문제 해결

| 증상 | 원인과 해결 |
|---|---|
| 버튼을 눌러도 아무 반응이 없음 | 파일을 더블클릭해서(`file://`) 열었어요. "내 컴퓨터에서 실행"처럼 서버로 여세요. |
| "마이크 권한이 거부됐어요" | 주소창 왼쪽 아이콘에서 마이크를 "허용"으로 바꾸고 새로고침. Claude 앱 안 브라우저라면 Chrome·Safari로 여세요. |
| "Whisper 모델을 먼저 불러오세요" | Whisper를 켰으면 "모델 불러오기"를 먼저 눌러야 녹음돼요. |
| Web Speech 체크가 회색 | 이 브라우저가 Web Speech를 지원하지 않아요(Firefox 160 미만, Firefox 안드로이드). Firefox를 업데이트하거나 Whisper로 재세요. |
| "기기 안 인식" 체크가 회색 | Safari거나 브라우저가 오래됐어요. Chrome 139+나 Firefox 160+에서 쓰세요. |
| 기기 안 인식이 "이 언어는 지원하지 않아요" | 그 브라우저에 한국어 기기 안 인식이 없어요. 서버 인식으로 재세요. |
| 서버 STT가 "HTTP …" 또는 "Failed to fetch" | 주소가 맞는지, 서버가 켜져 있는지, CORS를 허용하는지 확인하세요. |
| Whisper가 아주 느림 | WebGPU가 없으면 CPU(WASM)로 돌아요. tiny나 base로 바꾸세요. large-v3-turbo는 브라우저에서 매우 무거워요. |
| 조용한데 이상한 문장이 나옴 | Whisper가 무음에서 문장을 지어내는 현상(환각)이에요. 말하기 전후 무음을 줄이세요. |


## 주의
- **음성이 가는 곳:** Whisper(브라우저)는 이 컴퓨터 밖으로 보내지 않아요. 서버 STT는 적은 주소로 보내요. Web Speech는 Chrome이면 Google 서버, Safari면 Apple 서버로 보내요(기기 안 인식을 켜면 Chrome·Firefox는 기기 안에서 처리).
- **API 키:** 페이지에 저장하지 않아요. 키를 파일에 적거나 커밋하지 마세요.
- **비용:** AI API를 부르는 테스트는 비용이 들어요. 팀 규칙대로 정해진 날짜 전에는 돌리지 않아요. 유료 STT 키 입력란도 일부러 넣지 않았어요.
- **가짜 데이터:** sample-data.ts는 가짜예요. 이 데이터를 쓰는 코드는 팀 레포 main에 넣지 않아요.
- **검색 근사:** BM25는 nori 대신 글자 2-gram으로 근사했어요. 실제 검색 엔진을 정하면 그걸로 다시 재요.
- **녹음 파일:** "마지막 녹음 저장" 파일에는 목소리가 담기니 공유할 때 본인 동의를 받으세요.
- **공개:** 이 레포와 Pages 주소는 누구나 볼 수 있어요.
