"""LLM이 도구를 스스로 골라 쓰는 음성 에이전트 시험. 뜻이 하나뿐인 말은 agent_rules.json의 규칙으로 LLM 없이 바로 한다.

  python agent.py "잠 잘 때 듣기 좋은 거 틀어줘"   한 문장
  python agent.py                               대화 (끝내기: 빈 줄)
  python agent.py --eval                        정해 둔 대화로 채점

검색은 켜져 있는 시제품 서버(SEARCH_URL)를 쓴다. 서비스는 .env의 LLM_BASE_URL·LLM_API_KEY·LLM_MODEL로 바꾼다
(OpenAI 호환 /chat/completions). 부를 때마다 비용이 들 수 있다.
가짜 데이터: 영상 목록·시청 기록·플레이어. 혜성·상균 결과물 받으면 교체
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

from agent_rules import after_play, quick
from core.intent import parse
from core.search import load_videos

HERE = Path(__file__).parent
MAX_STEPS = 6  # 도구를 끝없이 부르지 않게

SYSTEM = """너는 시각장애인용 동영상 플랫폼의 음성 도우미다. 사용자의 말은 음성 인식 결과라 틀린 글자가 있을 수 있다.
- 영상은 반드시 search_videos나 get_history 결과에서만 고른다. 결과에 없는 영상을 지어내지 않는다.
- "틀어줘"처럼 재생을 원하면 되묻지 말고 가장 맞는 영상 하나를 골라 play_video로 튼다. "찾아줘"면 틀지 말고 말에 맞는 제목만 최대 3개 알려 준다.
- "저번에 보던 거"는 get_history에 있는 영상 중에서 고른다.
- 맞는 영상이 없으면 비슷하지 않은 것을 틀지 말고 없다고 말한다.
- 볼륨·이동·멈춤 같은 조작은 control_player로, 말한 순서대로 한다.
- 도구를 쓰기 전에 했다고 말하지 않는다. 답은 소리로 읽으므로 한국어 한두 문장으로, 별표 같은 기호와 v12 같은 ID 없이 쓴다."""


def _tool(name, description, props=None, required=()):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": props or {}, "required": list(required)}}}


ACTIONS = ["play", "pause", "seek", "volume", "mute", "unmute", "subtitle_on", "subtitle_off",
           "description_on", "description_off", "speed"]
TOOLS = [
    _tool("search_videos", "제목·내용으로 영상을 찾는다. 회차는 '작품 이름 21회'처럼 넣는다",
          {"query": {"type": "string", "description": "핵심 검색어"}}, ["query"]),
    _tool("get_video", "영상 하나의 설명과 태그를 본다", {"video_id": {"type": "string"}}, ["video_id"]),
    _tool("get_history", "사용자가 최근에 본 영상 목록(최근 순)과 멈춘 위치"),
    _tool("play_video", "영상을 재생한다", {"video_id": {"type": "string"},
          "start_seconds": {"type": "integer", "description": "이어 볼 위치. 처음부터면 0"}}, ["video_id"]),
    _tool("control_player", "지금 재생 중인 영상을 조작한다", {
        "action": {"type": "string", "enum": ACTIONS},
        "value": {"type": "number", "description": "seek은 초(뒤로는 음수), volume은 단계(-1, 1), speed는 배속"}}, ["action"]),
]


CONFIRM = {"donate"}  # 되돌릴 수 없는 일. LLM이 불러도 사용자가 바로 다음 말로 동의해야 실행한다
# 통째로 맞는 짧은 동의만 받는다. '응 근데 잠깐'처럼 다른 말이 섞이면 다시 묻는다
_YES = re.compile(r"(?:(?:응|어|네|예|그래|맞아|맞아요|좋아|좋아요|확인)[,\s]*)*(?:(?:보내|후원해|해)\s?(?:줘|주세요|요)?)?")


class Tools:
    def __init__(self, search_url: str):
        self.url = search_url
        self.videos = {v["video_id"]: v for v in load_videos(HERE / "data" / "videos.sample.json")}
        self.calls: list[tuple[str, dict]] = []  # 실제로 실행한 것만
        self.playing: str | None = None
        self.waiting: tuple | None = None  # 확인을 물어본 (도구, 값)
        self.agreed: tuple | None = None  # 사용자가 방금 동의한 (도구, 값)

    def hear(self, text: str) -> None:
        """사용자가 말할 때마다 부른다. 동의는 바로 앞에 물어본 것에만, 한 번만 통한다."""
        said = text.strip(" .!")
        self.agreed = self.waiting if said and _YES.fullmatch(said) else None
        self.waiting = None

    def now(self) -> str:
        """LLM이 묻지 않아도 되게 말 뒤에 붙이는 현재 상태."""
        v = self.videos.get(self.playing)
        return f"\n(지금 재생 중: {v['title']}, 채널 {v['channel']})" if v else "\n(재생 중인 영상 없음)"

    def run(self, name: str, args: dict) -> dict:
        """모델이 준 이름과 값은 믿지 않고 확인한다. 틀리면 오류를 돌려줘 모델이 고치게 한다."""
        fn = getattr(self, "do_" + name, None)
        if not fn:
            return {"error": f"없는 도구: {name}"}
        if name in CONFIRM:
            if self.agreed != (name, args):
                self.waiting = (name, args)
                return {"error": "아직 실행하지 않았다. 값을 말하며 정말 할지 사용자에게 물어라. 동의하면 같은 값으로 다시 불러라"}
            self.agreed = None
        try:
            out = fn(**args)
        except (TypeError, KeyError, ValueError) as e:
            return {"error": f"값이 틀렸어요: {e}"}
        except httpx.HTTPError as e:
            return {"error": f"검색 서버 오류: {type(e).__name__}"}
        if "error" not in out:
            self.calls.append((name, args))
        return out

    def do_search_videos(self, query: str) -> dict:
        r = httpx.post(self.url, json={"q": query, "k": 5}, timeout=10)
        r.raise_for_status()
        return {"results": [{k: h[k] for k in ("video_id", "title", "channel")} for h in r.json()["results"]]}

    def do_get_video(self, video_id: str) -> dict:
        return {k: self.videos[video_id][k] for k in ("title", "channel", "description", "tags")}

    def do_get_history(self) -> dict:
        return {"history": [{"video_id": i, "title": self.videos[i]["title"], "stopped_at_seconds": s}
                            for i, s in (("v18", 754), ("v22", 60), ("v35", 1200))]}

    def do_play_video(self, video_id: str, start_seconds: int = 0) -> dict:
        title = self.videos[video_id]["title"]  # 없는 영상이면 KeyError. 보던 영상은 그대로 둔다
        self.playing = video_id
        return {"playing": title, "start_seconds": start_seconds}

    def do_control_player(self, action: str, value: float | None = None) -> dict:
        if action not in ACTIONS:
            raise ValueError(action)
        if action in ("seek", "volume", "speed") and value is None:
            raise ValueError(f"{action}에는 value가 필요해요")
        if not self.playing:
            return {"error": "재생 중인 영상이 없어요"}
        return {"ok": True}


def llm_request(messages: list[dict], tools: list[dict]) -> dict:
    """설정된 서비스에 보낼 httpx.post 인자."""
    missing = [k for k in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL") if not os.getenv(k)]
    if missing:
        raise SystemExit(f".env에 {', '.join(missing)}을(를) 넣어 주세요")
    return {"url": os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions",
            "headers": {"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"},
            "json": {"model": os.environ["LLM_MODEL"], "messages": messages, "tools": tools, "temperature": 0, "max_tokens": 2048,
                     **json.loads(os.getenv("LLM_EXTRA_BODY") or "{}")}}  # 서비스마다 다른 옵션


def ask_llm(messages: list[dict]) -> dict:
    """한 번 묻고 assistant 메시지를 돌려준다."""
    for _ in range(5):
        r = httpx.post(**llm_request(messages, TOOLS), timeout=60)
        if r.status_code != 429:
            break
        # shortcut: 호출 한도에 걸리면 15초씩 기다린다. 서비스에 넣을 때는 바로 "잠시 후 다시"로 답한다
        time.sleep(15)
        ask_llm.waited += 15
    if r.is_error:
        raise RuntimeError(f"LLM 오류 {r.status_code}: {r.text[:300]}")
    return r.json()["choices"][0]["message"]


ask_llm.waited = 0  # 한도 때문에 기다린 시간(채점 시간에서 뺀다)


# 영상을 찾는 말이 분명할 때만 미리 찾는다. 관계없는 결과를 넣으면 LLM이 헷갈린다(45개 중 3~4개 틀림)
_WANTS_VIDEO = re.compile(r"(?:^|\s)(?:틀어|틀고|재생|찾아|검색|(?:보여|들려)\s?(?:줘|주))|영상\s?(?:뭐\s?)?있어")
# 방금 되물은 것의 답일 수 있어 LLM이 맡는 말
_MAYBE_ANSWER = re.compile(r"그만|취소|멈|정지|스톱|됐|^(?:다시|계속)?\s?(?:틀어|재생)|^(?:그|이)")
_NO = re.compile(r"(?:(?:아니|아니야|아니요|아니오|됐어|취소)[,\s]*)*(?:(?:취소|안)\s?해|취소|하지\s?마|보내지\s?마|그만)?(?:\s?(?:줘|주세요|요|둬))?")
_OTHER_TOOL = re.compile(r"배속|속도|구독|채널|댓글|채팅|라이브|목록|화면|말고")


def lookup(text: str) -> tuple[str, dict] | None:
    """LLM이 첫 번째로 부를 만한 조회."""
    s = parse(text).search
    if not s or not _WANTS_VIDEO.search(text) or _OTHER_TOOL.search(text):
        return None
    if s.slots.get("history"):
        return "get_history", {}
    return ("search_videos", {"query": s.query}) if s.inferable and s.query else None


class Agent:
    def __init__(self, tools: Tools, llm=ask_llm, log=lambda *_: None, system: str = SYSTEM):
        self.tools, self.llm, self.log = tools, llm, log
        self.messages = [{"role": "system", "content": system}]
        self.found: list[str] = []  # 바로 앞에서 규칙이 읽어 준 영상. '그거 틀어줘'에 쓴다
        self.offer: str | None = None  # 규칙이 직접 물어본 확인 질문

    def say(self, text: str) -> str:
        asked = self.tools.waiting or "?" in self.messages[-1]["content"]  # 방금 되물었으면 '그만'도 그 답이라 LLM이 맡는다
        found, offered = self.found, self.offer and self.messages[-1]["content"] == self.offer
        self.found, self.offer = [], None
        self.tools.hear(text)
        self.messages.append({"role": "user", "content": text + self.tools.now()})
        if offered:  # 규칙이 값을 말하며 물어본 것만 규칙이 이어서 처리한다
            if self.tools.agreed and self._run(self._calls([self.tools.agreed])):
                return self._answer("보냈어요.")
            if (said := text.strip(" .!")) and _NO.fullmatch(said):
                return self._answer("보내지 않을게요.")
        reads = []

        def read(name, args):
            reads.append(name)
            self._run(self._calls([(name, args)]))
            return json.loads(self.messages[-1]["content"])

        fast = None if asked and (offered or _MAYBE_ANSWER.search(text)) else quick(text, self.tools, read, found)
        if fast:
            calls, answer, self.found = fast
            if not calls or self._run(self._calls(calls)):
                return self._answer(answer)
            if self.tools.waiting:
                self.offer = answer
                return self._answer(answer)
            self.found = []
        if not (asked or fast or reads) and (first := lookup(text)):  # 미리 찾아 두면 '틀어줘'에서 LLM을 한 번 덜 기다린다
            self._run(self._calls([first]))
        for _ in range(MAX_STEPS):
            m = self.llm(self.messages)
            if not m.get("tool_calls"):
                self.messages.append({"role": "assistant", "content": m.get("content") or ""})
                return (m.get("content") or "").strip()
            if self._run(m) and not asked and (done := after_play(text, self.tools, m["tool_calls"])):
                return self._answer(done)  # 답 문장만 만들려고 LLM을 한 번 더 기다리지 않는다
        return "요청을 끝내지 못했어요. 다시 말해 주세요."

    def _answer(self, text: str) -> str:
        self.messages.append({"role": "assistant", "content": text})
        return text

    def _calls(self, calls: list[tuple[str, dict]]) -> dict:
        """규칙이 부르는 도구도 LLM이 부른 것과 똑같이 대화에 남겨 LLM이 알게 한다."""
        return {"tool_calls": [{"id": f"quick_{len(self.messages)}_{i}", "type": "function",
                                "function": {"name": n, "arguments": json.dumps(a, ensure_ascii=False)}} for i, (n, a) in enumerate(calls)]}

    def _run(self, m: dict) -> bool:
        """도구를 부르고 결과를 대화에 남긴다. 모두 성공했으면 True."""
        ok = True
        self.messages.append({"role": "assistant", "content": m.get("content") or "", "tool_calls": m["tool_calls"]})
        for c in m["tool_calls"]:
            f = c["function"]
            try:
                args = json.loads(f["arguments"] or "{}")
                out = self.tools.run(f["name"], args) if isinstance(args, dict) else {"error": "값은 JSON 객체여야 해요"}
            except json.JSONDecodeError:
                out = {"error": "값이 JSON이 아니에요"}
            ok = ok and "error" not in out
            out = json.dumps(out, ensure_ascii=False)
            self.log(f"  → {f['name']}({f['arguments']})\n    {out[:200]}")
            self.messages.append({"role": "tool", "tool_call_id": c["id"], "content": out})
        return ok


def played(vid, start=None):
    return lambda t, a: t.playing == vid and (start is None or any(
        n == "play_video" and x.get("start_seconds") == start for n, x in t.calls))


def controls(*want):
    return lambda t, a: [(x["action"], x.get("value")) for n, x in t.calls if n == "control_player"] == list(want)


def listed(*titles):  # 틀지 않고 제목을 말했는지
    return lambda t, a: t.playing is None and any(x in a for x in titles)


def nothing(t, a):
    return t.playing is None and any(w in a for w in ("없", "못 찾", "찾지 못"))


# (이름, 말한 문장들, 처음에 재생 중인 영상, 통과 조건). 마지막 문장까지 한 뒤에 본다
CASES = [
    ("뜻으로 찾아 재생", ["잠 잘 때 듣기 좋은 피아노 틀어줘"], None, played("v36")),
    ("회차", ["저택의 비밀 이십일 회 틀어줘"], None, played("v4")),
    ("STT 오류", ["떡뽁이 레시피 틀어 줘"], None, played("v22")),
    ("목록만", ["강아지 훈련 영상 찾아줘"], None, lambda t, a: listed("강아지 산책 훈련")(t, a) and "수어" not in a),
    ("없는 작품", ["대장금 이십일 회 틀어줘"], None, nothing),
    ("없는 회차", ["저택의 비밀 구십구 회 틀어줘"], None, nothing),
    ("명령 2개", ["볼륨 올리고 십 초 뒤로 가 줘"], "v1", controls(("volume", 1), ("seek", -10))),
    ("명령 + 검색", ["자막 켜고 요가 영상 찾아줘"], "v1", lambda t, a: controls(("subtitle_on", None))(t, a) and "요가" in a),
    ("이어 보기", ["저번에 보던 드라마 이어서 틀어줘"], None, played("v18", 754)),
    ("기록에서 고르기", ["저번에 보던 거 중에 요리하는 거 틀어줘"], None, played("v22")),
    ("번호로 고르기", ["저택의 비밀 1회 찾아줘", "그거 틀어줘"], None, lambda t, a: t.after == [None, "v9"]),
    ("다음 화", ["닥터 하늘 1회 틀어줘", "다음 화 틀어줘"], None, lambda t, a: t.after == ["v12", "v13"]),
    ("내용 물어보기", ["저택의 비밀 22회 무슨 내용이야?"], None, lambda t, a: t.playing is None and "일기장" in a),
    ("두 단계", ["김장 영상 틀고 볼륨 올려줘"], None, lambda t, a: t.playing in ("v1", "v25") and controls(("volume", 1))(t, a)),
]


def evaluate(url: str) -> None:
    ok, times, unreadable = 0, [], 0
    print(f"모델 {os.getenv('LLM_MODEL')} · 추가 옵션 {os.getenv('LLM_EXTRA_BODY') or '없음'}")
    for name, says, playing, check in CASES:
        tools = Tools(url)
        tools.playing, tools.after = playing, []  # after: 문장마다 끝났을 때 재생 중인 영상
        trace: list[str] = []
        agent, answer = Agent(tools, log=trace.append), ""
        try:
            for s in says:
                t0 = time.perf_counter() - ask_llm.waited
                answer = agent.say(s)
                tools.after.append(tools.playing)
                times.append(time.perf_counter() - ask_llm.waited - t0)
            passed = check(tools, answer)
        except (RuntimeError, httpx.HTTPError) as e:
            passed, answer = False, f"{type(e).__name__}: {e}"
        ok += passed
        unreadable += bool(re.search(r"\bv\d+|\*", answer))  # 소리로 읽기 나쁜 답
        print(f"{'O' if passed else 'X'} {name}: {' / '.join(says)} → {answer}")
        if not passed:
            print("\n".join(trace))
    times.sort()
    if times:
        print(f"\n{ok}/{len(CASES)} 통과 · 답까지 중앙값 {times[len(times) // 2]:.1f}초, 최대 {times[-1]:.1f}초 ({len(times)}문장) · 기호·ID가 섞인 답 {unreadable}개")


if __name__ == "__main__":
    load_dotenv(HERE / ".env")  # 이미 있는 환경 변수가 먼저라 실행할 때 바꿔 넣을 수 있다
    url = os.getenv("SEARCH_URL") or "http://localhost:8000/api/search"
    if sys.argv[1:] == ["--eval"]:
        evaluate(url)
    else:
        agent = Agent(Tools(url), log=print)
        if sys.argv[1:]:
            print(agent.say(" ".join(sys.argv[1:])))
        else:
            while text := input("말: ").strip():
                print(agent.say(text))
