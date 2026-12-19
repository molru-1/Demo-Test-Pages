# 바로가기

설치 없이 브라우저에서 바로 열려요(GitHub Pages). main에 푸시하면 1분쯤 뒤 반영돼요.

**테스트 페이지**
| 페이지 | 하는 일 |
|---|---|
| [STT 테스트](https://molru-1.github.io/STT-Test/stt-test.html) | Web Speech·Whisper·서버 STT의 정확도·지연 비교 |
| [검색 알고리즘 테스트](https://molru-1.github.io/STT-Test/search-test.html) | BM25·벡터·하이브리드·리랭커 비교 |
| [RAG 테스트](https://molru-1.github.io/STT-Test/rag-test.html) | 키·Base URL·모델을 골라 답변 출처 정확도 채점 |
| [접근성 테스트](https://molru-1.github.io/STT-Test/a11y-test.html) | axe 자동 검사, 구조 보기, 스크린 리더 확인 기록 |

**와이어프레임 Demo** (모양만, 기능 없음)
| [1. 체험 계정 시작](https://molru-1.github.io/STT-Test/Demo/index.html) | [2. 홈](https://molru-1.github.io/STT-Test/Demo/home.html) | [3. 검색 결과](https://molru-1.github.io/STT-Test/Demo/search.html) | [4. 재생](https://molru-1.github.io/STT-Test/Demo/play.html) | [5. 라이브](https://molru-1.github.io/STT-Test/Demo/live.html) | [6. 설정](https://molru-1.github.io/STT-Test/Demo/settings.html) |
|---|---|---|---|---|---|

**문서**
- [브라우저·스크린 리더 비교](BROWSER_SCREEN_READER.md)
- [스크린 리더 사용 안내](SCREEN_READER_GUIDE.md)

---

# STT 테스트 페이지 사용법

같은 말을 여러 STT 엔진에 넣고 **정확도(CER)·지연·처리 속도(RTF)**를 비교하는 조사용 페이지예요.


- 파일: [stt-test.html](stt-test.html) (이 파일 하나로 동작, 다른 파일 필요 없음)
- 작성: 준우 · 2026-12-19


# 찾은 문제와 해결
- 인식을 잘 못함 -> 볼륨 증폭기능과 간단한 잡음제거기능을 넣는다.
  


## 1. 실행

맨 위 바로가기로 열면 돼요. 내 컴퓨터에서 고친 파일을 시험할 때만 아래처럼 서버를 띄워요.

```bash
git clone https://github.com/molru-1/STT-Test.git
cd STT-Test && python3 -m http.server 8000
```

**Chrome이나 Safari**에서 `http://localhost:8000/stt-test.html`을 열어요.

- 마이크는 `localhost`나 `https` 주소에서만 열려요. 휴대폰에서는 위 https 주소를 쓰세요.
- **Claude 앱 안 브라우저는 마이크를 막아요.** "마이크 권한이 거부됐어요"가 나오면 Chrome이나 Safari로 여세요.

## 2. 브라우저별로 되는 것

| 브라우저 | Web Speech | Whisper(브라우저 안) | 서버 STT |
|---|---|---|---|
| Chrome·Edge | ✅ 기본은 Google 서버, 139+는 기기 안 인식 선택 가능 | ✅ WebGPU 있으면 빠름 | ✅ |
| Safari | ✅ 14.1+, Apple 엔진(기기 안 인식 선택 없음) | ✅ | ✅ |
| Firefox 데스크톱 | ✅ 160+, 기기 안 인식 선택 가능. 160 미만이면 페이지가 Whisper를 자동으로 켜 줌 | ✅ (WASM) | ✅ |
| Firefox 안드로이드 | ❌ 지원 안 함 | ✅ (WASM) | ✅ |
| Claude 앱 안 브라우저 | ❌ 마이크 막힘 | ❌ 마이크 막힘 | ❌ 마이크 막힘 |

## 3. 측정 순서

1. **환경 확인 (1번 영역):** 브라우저, Web Speech 지원, WebGPU 여부를 봐요.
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

## 4. 지표 뜻

| 지표 | 뜻 | 좋은 값 |
|---|---|---|
| CER | 글자 오류율 = 편집 거리 ÷ 정답 글자 수. 띄어쓰기·문장부호는 빼고 계산 | 낮을수록 좋음 |
| 정확히 일치 | 띄어쓰기·문장부호를 뺀 뒤 정답과 완전히 같은 비율 | 높을수록 좋음 |
| 지연 | "녹음 끝"을 누른 순간 → 최종 글자가 나온 순간. Web Speech가 말하는 도중에 이미 끝냈으면 0 | 명령 1초 이내 목표 |
| 첫 결과 | Web Speech만. 녹음 시작 → 첫 중간 결과 | 낮을수록 좋음 |
| RTF | 처리 시간 ÷ 녹음 길이. 1보다 작으면 실시간보다 빠름 | 1 미만 |

"21회"와 "이십일 회"는 다른 글자로 세요. 숫자 후처리 전 상태를 보려는 것이에요.

## 5. 추천 테스트 계획

| 조건 | 조합 |
|---|---|
| 사람 | 2~3명 |
| 장소 | 조용한 곳 / 시끄러운 곳 |
| 브라우저 | Chrome / Safari / Firefox 데스크톱 160+ |
| Web Speech 방식 | 서버 인식 / 기기 안 인식(Chrome·Firefox만) |
| 엔진 | Web Speech + Whisper base 동시 → 같은 녹음으로 small, large-v3-turbo 다시 돌리기 |

브라우저마다 CSV를 내보내서 모으면 4주차 서버 Whisper 비교 때 기준값으로 써요.

## 6. 문제 해결

| 증상 | 원인과 해결 |
|---|---|
| 버튼을 눌러도 아무 반응이 없음 | 파일을 더블클릭해서(`file://`) 열었어요. 1번처럼 서버로 여세요. |
| "마이크 권한이 거부됐어요" | 주소창 왼쪽 아이콘에서 마이크를 "허용"으로 바꾸고 새로고침. Claude 앱 안 브라우저라면 Chrome·Safari로 여세요. |
| "Whisper 모델을 먼저 불러오세요" | Whisper를 켰으면 "모델 불러오기"를 먼저 눌러야 녹음돼요. |
| Web Speech 체크가 회색 | 이 브라우저가 Web Speech를 지원하지 않아요(Firefox 160 미만, Firefox 안드로이드). Firefox를 업데이트하거나 Whisper로 재세요. |
| "기기 안 인식" 체크가 회색 | Safari거나 브라우저가 오래됐어요. Chrome 139+나 Firefox 160+에서 쓰세요. |
| 기기 안 인식이 "이 언어는 지원하지 않아요" | 그 브라우저에 한국어 기기 안 인식이 없어요. 서버 인식으로 재세요. |
| 서버 STT가 "HTTP …" 또는 "Failed to fetch" | 주소가 맞는지, 서버가 켜져 있는지, CORS를 허용하는지 확인하세요. |
| Whisper가 아주 느림 | WebGPU가 없으면 CPU(WASM)로 돌아요. tiny나 base로 바꾸세요. large-v3-turbo는 브라우저에서 매우 무거워요. |
| 조용한데 이상한 문장이 나옴 | Whisper가 무음에서 문장을 지어내는 현상(환각)이에요. 말하기 전후 무음을 줄이세요. |

## 7. 주의
- 음성이 가는 곳: **Whisper(브라우저)**는 이 컴퓨터 밖으로 보내지 않아요. **서버 STT**는 적은 주소로 보내요. **Web Speech**는 Chrome이면 Google 서버, Safari면 Apple 서버로 보내요.
- 유료 STT API 키 입력란은 일부러 넣지 않았어요(팀 규칙: 비용이 드는 작업은 날짜 전에 하지 않음).
- 녹음 파일("마지막 녹음 저장")에는 목소리가 담기니 공유할 때 본인 동의를 받으세요.

## 다른 조사 페이지·문서

STT 말고도 검색·RAG·접근성 조사 자료를 이 레포에 같이 둬요. 서비스 코드가 아니라서 팀 레포에는 넣지 않아요. 실행 방법은 위와 같고, 아래 HTML 페이지는 ES 모듈을 쓰니 꼭 서버로 여세요.

| 파일 | 하는 일 |
|---|---|
| [search-test.html](search-test.html) | BM25, 벡터, 하이브리드(RRF), 리랭커의 Hit@k·MRR·지연 비교 |
| [rag-test.html](rag-test.html) | 키·Base URL·모델을 골라 RAG 답변의 출처 정확도, "찾지 못했습니다" 처리, 지연·토큰 측정 |
| [a11y-test.html](a11y-test.html) | axe-core 자동 검사, 제목·랜드마크·상태 알림·Tab 순서 보기, 스크린 리더 직접 확인 기록 |
| [BROWSER_SCREEN_READER.md](BROWSER_SCREEN_READER.md) | Chrome·Safari, VoiceOver·NVDA·TalkBack 기능과 단점 |
| [SCREEN_READER_GUIDE.md](SCREEN_READER_GUIDE.md) | 스크린 리더 처음 쓰는 팀원용 사용 안내 |
| sample-data.js | 검색·RAG용 **가짜 데이터**. 혜성·건호·정혁 님 결과물 받으면 교체 |
| search-core.js | BM25, 벡터, RRF, 채점 함수 (검색·RAG 페이지가 같이 씀) |
| research.css | 위 페이지들의 공통 스타일 |

### 주의
- API 키는 페이지에 저장하지 않아요. 키를 파일에 적거나 커밋하지 마세요.
- AI API를 부르는 테스트는 비용이 들어요. 팀 규칙대로 정해진 날짜 전에는 돌리지 않아요.
- 샘플 데이터는 가짜예요. 이 데이터를 쓰는 코드는 팀 레포 main에 넣지 않아요.
- BM25는 nori 대신 글자 2-gram으로 근사했어요. 실제 검색 엔진을 정하면 그걸로 다시 재요.
