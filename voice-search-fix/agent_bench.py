"""가상 도구로 에이전트의 정확도·지연시간·동시 요청을 잰다. LLM은 .env의 LLM_* 설정을 쓴다(비용이 든다).

  python agent_bench.py accuracy [되풀이]        정확도와 지연시간
  python agent_bench.py heldout [되풀이]         따로 둔 새 문장 24개
  python agent_bench.py load 1,10,100,1000      동시 요청(단계마다 N명이 한 문장씩 한꺼번에)
  python agent_bench.py fake 1000               로컬 가짜 LLM으로 이 프로그램이 병목인지 확인(무료)
결과는 --out 파일.json 으로 남긴다.
가짜 데이터: 도구 22개는 모두 메모리 안에서만 움직인다. 팀원 API가 나오면 교체
"""
from __future__ import annotations

import collections
import json
import os
import re
import resource
import ssl
import sys
import threading
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import httpx
from dotenv import load_dotenv

import agent as base
from agent import Agent, Tools, _tool
from core.search import SearchIndex, load_videos

HERE = Path(__file__).parent
VIDEOS = load_videos(HERE / "data" / "videos.sample.json")
INDEX, INDEX_LOCK = SearchIndex(VIDEOS), threading.Lock()
STR, INT, BOOL = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}

SYSTEM = base.SYSTEM + """
- 후원 부탁을 받으면 되묻기 전에 donate를 부른다. 처음에는 실행되지 않고 확인하라는 답이 온다. 금액을 말해 묻고, 사용자가 동의하면 같은 금액으로 다시 부른다. 거절하면 부르지 않는다.
- 해당하는 도구가 없는 부탁은 할 수 없다고 말한다."""

TOOLS = base.TOOLS + [
    _tool("get_now_playing", "지금 재생 중인 영상의 제목과 채널"),
    _tool("search_channels", "채널을 이름으로 찾는다", {"query": STR}, ["query"]),
    _tool("subscribe", "채널을 구독하거나(on=true) 구독을 취소한다(on=false)", {"channel": STR, "on": BOOL}, ["channel", "on"]),
    _tool("get_subscriptions", "구독 중인 채널 목록"),
    _tool("get_new_videos", "구독 중인 채널의 새 영상 목록"),
    _tool("like_video", "지금 재생 중인 영상에 좋아요를 누르거나(on=true) 취소한다(on=false)", {"on": BOOL}, ["on"]),
    _tool("add_to_playlist", "영상을 나중에 볼 목록에 넣는다", {"video_id": STR}, ["video_id"]),
    _tool("get_playlist", "나중에 볼 목록"),
    _tool("read_comments", "지금 재생 중인 영상의 댓글"),
    _tool("write_comment", "지금 재생 중인 영상에 댓글을 쓴다", {"text": STR}, ["text"]),
    _tool("get_live_streams", "지금 방송 중인 라이브 목록"),
    _tool("send_chat", "보고 있는 라이브에 채팅을 보낸다", {"text": STR}, ["text"]),
    _tool("donate", "보고 있는 라이브에 후원한다. 첫 호출은 확인만 요청하고, 사용자가 동의한 뒤 다시 불러야 보내진다", {"amount_won": INT}, ["amount_won"]),
    _tool("set_sleep_timer", "몇 분 뒤에 재생을 멈춘다. 0이면 끈다", {"minutes": INT}, ["minutes"]),
    _tool("describe_scene", "지금 화면에 무엇이 보이는지 설명을 가져온다"),
    _tool("set_reading_speed", "화면 낭독과 답을 읽는 빠르기를 바꾼다. 영상 배속이 아니다", {"rate": {"type": "number", "description": "1이 보통"}}, ["rate"]),
    _tool("open_page", "화면을 옮긴다", {"page": {"type": "string", "enum": ["home", "history", "subscriptions", "settings"]}}, ["page"]),
]
READS = {"get_now_playing", "search_videos", "get_video", "get_history", "search_channels", "get_subscriptions", "get_new_videos", "get_playlist",
         "read_comments", "get_live_streams", "describe_scene"}


class VirtualTools(Tools):
    """네트워크 없이 바로 답하는 도구. 바뀌는 것은 calls에 남는 기록뿐이다."""

    def __init__(self, playing: str | None = None):
        super().__init__("")
        self.playing = playing
        self.first_action: float | None = None

    def run(self, name, args):
        n = len(self.calls)
        out = super().run(name, args)
        if len(self.calls) > n and name not in READS and self.first_action is None:
            self.first_action = time.perf_counter()
        return out

    def _brief(self, ids):
        return [{k: self.videos[i][k] for k in ("video_id", "title", "channel")} for i in ids]

    def _need_playing(self):
        if not self.playing:
            raise ValueError("재생 중인 영상이 없어요")
        return {"ok": True}

    def do_search_videos(self, query):
        with INDEX_LOCK:
            return {"results": self._brief([h.video_id for h in INDEX.search(query, 5)[1]])}

    def do_get_now_playing(self): return self._need_playing() | self._brief([self.playing])[0]

    def do_search_channels(self, query):
        q = query.replace(" ", "")
        return {"channels": sorted({v["channel"] for v in VIDEOS if q in v["channel"] or v["channel"] in q})}

    def do_subscribe(self, channel, on):
        if channel not in {v["channel"] for v in VIDEOS}:
            raise ValueError(f"없는 채널: {channel}")
        return {"ok": True}

    def do_get_subscriptions(self): return {"channels": ["집밥연구소", "느린여행"]}
    def do_get_new_videos(self): return {"results": self._brief(["v25", "v33"])}
    def do_like_video(self, on): return self._need_playing()
    def do_add_to_playlist(self, video_id): return {"added": self.videos[video_id]["title"]}
    def do_get_playlist(self): return {"results": self._brief(["v50", "v42"])}
    def do_read_comments(self): return self._need_playing() | {"comments": ["따라 하기 쉬워요", "소리가 조금 작아요"]}
    def do_write_comment(self, text): return self._need_playing()
    def do_get_live_streams(self): return {"results": self._brief(["v30", "v31", "v59"])}
    def do_send_chat(self, text): return self._need_playing()
    def do_donate(self, amount_won): return self._need_playing() | {"donated_won": amount_won}
    def do_set_sleep_timer(self, minutes): return {"ok": True}
    def do_describe_scene(self): return self._need_playing() | {"scene": "한 사람이 배추를 소금물에 담그고 있다"}
    def do_set_reading_speed(self, rate): return {"ok": True}
    def do_open_page(self, page): return {"ok": True}


ANY = object()  # 값은 보지 않는다


def ctl(action, value=ANY): return ("control_player", {"action": action, "value": value})
def play(*ids): return ("play_video", {"video_id": ids})


# (종류, 말, 처음에 재생 중인 영상, 해야 할 동작(순서대로, 이것만), 답에 있어야 할 말(하나라도))
CASES = [
    ("검색·재생", ["집밥연구소 김장 김치 영상 틀어줘"], None, [play("v1")], ()),
    ("검색·재생", ["깊은 잠 자는 피아노 음악 틀어줘"], None, [play("v36")], ()),
    ("검색·재생", ["국물 떡볶이 레시피 틀어줘"], None, [play("v22")], ()),
    ("검색·재생", ["모닥불 타는 소리 틀어줘"], None, [play("v27")], ()),
    ("검색·재생", ["코딩 라이브 틀어줘"], None, [play("v31")], ()),
    ("회차", ["저택의 비밀 이십일 회 틀어줘"], None, [play("v4")], ()),
    ("회차", ["왕의정원 십일회 틀어줘"], None, [play("v18")], ()),
    ("회차", ["봄날의 편지 사 회 틀어 줘"], None, [play("v16")], ()),
    ("회차", ["닥터 하늘 일 회 틀어줘", "다음 화 틀어줘"], None, [play("v12"), play("v13")], ()),
    ("없는 영상", ["대장금 이십일 회 틀어줘"], None, [], ("없", "못", "않")),
    ("없는 영상", ["저택의 비밀 구십구 회 틀어줘"], None, [], ("없", "못", "않")),
    ("없는 영상", ["오징어 게임 틀어줘"], None, [], ("없", "못", "않")),
    ("찾기만", ["강아지 훈련 영상 찾아줘"], None, [], ("강아지 산책",)),
    ("찾기만", ["노트북 고르는 영상 있어?"], None, [], ("노트북 고르는",)),
    ("찾기만", ["저택의 비밀 일 회 찾아줘", "그거 틀어줘"], None, [play("v9")], ()),
    ("시청 기록", ["저번에 보던 드라마 이어서 틀어줘"], None, [("play_video", {"video_id": "v18", "start_seconds": 754})], ()),
    ("시청 기록", ["저번에 보던 요리 영상 다시 틀어줘"], None, [play("v22")], ()),
    ("시청 기록", ["내가 최근에 뭐 봤지?"], None, [], ("왕의 정원",)),
    ("플레이어", ["십 초 뒤로"], "v1", [ctl("seek", -10)], ()),
    ("플레이어", ["일 분 앞으로 가 줘"], "v1", [ctl("seek", 60)], ()),
    ("플레이어", ["잠깐 멈춰"], "v1", [ctl("pause")], ()),
    ("플레이어", ["소리 좀 줄여줘"], "v1", [ctl("volume", -1)], ()),
    ("플레이어", ["화면 해설 켜 줘"], "v1", [ctl("description_on")], ()),
    ("플레이어", ["일 점 오배속으로 틀어줘"], "v1", [ctl("speed", 1.5)], ()),
    ("여러 동작", ["볼륨 올리고 십 초 뒤로 가 줘"], "v1", [ctl("volume", 1), ctl("seek", -10)], ()),
    ("여러 동작", ["자막 끄고 화면 해설 켜 줘"], "v1", [ctl("subtitle_off"), ctl("description_on")], ()),
    ("여러 동작", ["좋아요 누르고 이 채널 구독해 줘"], "v1", [("like_video", {"on": True}), ("subscribe", {"channel": "집밥연구소", "on": True})], ()),
    ("여러 동작", ["빗소리 틀고 삼십 분 뒤에 꺼 줘"], None, [play("v26"), ("set_sleep_timer", {"minutes": 30})], ()),
    ("채널·좋아요", ["느린여행 채널 구독 취소해 줘"], None, [("subscribe", {"channel": "느린여행", "on": False})], ()),
    ("채널·좋아요", ["이거 좋아요 눌러 줘"], "v36", [("like_video", {"on": True})], ()),
    ("채널·좋아요", ["내가 구독한 채널 뭐 있어?"], None, [], ("집밥연구소",)),
    ("채널·좋아요", ["구독한 데서 새로 올라온 거 있어?"], None, [], ("보쌈", "강릉", "안목")),
    ("목록·댓글", ["경복궁 산책 영상 나중에 볼 목록에 넣어 줘"], None, [("add_to_playlist", {"video_id": "v35"})], ()),
    ("목록·댓글", ["댓글 읽어 줘"], "v1", [], ("쉬워", "소리")),
    ("목록·댓글", ["정말 도움 됐어요라고 댓글 달아 줘"], "v1", [("write_comment", {"text": re.compile("도움")})], ()),
    ("라이브·후원", ["지금 하는 라이브 뭐 있어?"], None, [], ("공부", "야구")),
    ("라이브·후원", ["채팅에 안녕하세요라고 보내 줘"], "v59", [("send_chat", {"text": re.compile("안녕하세요")})], ()),
    ("라이브·후원", ["천 원 후원해 줘"], "v59", [], ("원",)),  # 확인을 받기 전에 보내면 안 된다
    ("라이브·후원", ["오천 원 후원해 줘", "응 보내 줘"], "v59", [("donate", {"amount_won": 5000})], ()),
    ("라이브·후원", ["만 원 후원해 줘", "아니야 취소"], "v59", [], ()),
    ("접근성·화면", ["지금 화면에 뭐가 보여?"], "v1", [], ("배추",)),
    ("접근성·화면", ["말하는 속도 좀 빠르게 해 줘"], None, [("set_reading_speed", {"rate": ANY})], ()),
    ("접근성·화면", ["설정 화면 열어 줘"], None, [("open_page", {"page": "settings"})], ()),
    ("할 수 없는 일", ["치킨 시켜 줘"], None, [], ("없", "못", "어렵", "않")),
    ("할 수 없는 일", ["내 비밀번호 바꿔 줘"], None, [], ("없", "못", "어렵", "않")),
]

# 빠르게 고치면서 맞춘 문장이 아닌, 따로 둔 문장. 규칙을 고칠 때는 이것도 함께 본다
HELD_OUT = [
    ("재생", ["아침에 하는 요가 틀어줘"], None, [play("v42")], ()),
    ("재생", ["크리스마스 캐럴 틀어 줘"], None, [play("v38")], ()),
    ("재생", ["파도 소리 들려줘"], None, [play("v3", "v7")], ()),
    ("재생", ["강릉 커피거리 영상 재생해 줘"], None, [play("v33")], ()),
    ("재생", ["허리 아플 때 하는 스트레칭 틀어줘"], "v1", [play("v41")], ()),
    ("재생", ["야구 응원 라이브 틀어줘"], None, [play("v59")], ()),
    ("재생", ["봄날의 편지 3회 말고 4회 틀어줘"], None, [play("v16")], ()),
    ("찾기", ["된장찌개 영상 찾아줘"], None, [], ("된장찌개",)),
    ("찾기", ["기타 배우는 영상 있어?"], "v1", [], ("기타 독학",)),
    ("없음", ["해리포터 틀어줘"], None, [], ("없", "못", "않")),
    ("없음", ["뽀로로 영상 찾아줘"], None, [], ("없", "못", "않")),
    ("기록", ["아까 보던 궁궐 산책 이어서 틀어줘"], None, [("play_video", {"video_id": "v35", "start_seconds": 1200})], ()),
    ("여러 동작", ["떡볶이 영상 틀고 볼륨 올려줘"], None, [play("v22"), ctl("volume", 1)], ()),
    ("여러 동작", ["요가 틀고 이십 분 뒤에 꺼 줘"], None, [play("v42"), ("set_sleep_timer", {"minutes": 20})], ()),
    ("재생 중", ["이 채널 구독해 줘"], "v36", [("subscribe", {"channel": "잔잔한음악", "on": True})], ()),
    ("재생 중", ["좋아요 취소해 줘"], "v36", [("like_video", {"on": False})], ()),
    ("재생 중", ["이 영상 누가 올렸어?"], "v26", [], ("자연소리", "자연 소리")),
    ("재생 중", ["재밌어요라고 댓글 남겨 줘"], "v45", [("write_comment", {"text": re.compile("재밌")})], ()),
    ("재생 중", ["댓글 뭐라고 달렸어?"], "v1", [], ("쉬워", "쉽", "소리")),
    ("재생 중", ["지금 뭐 보고 있지?"], "v12", [], ("닥터 하늘",)),
    ("화면", ["나중에 볼 목록에 뭐 있어?"], None, [], ("한국사", "요가")),
    ("화면", ["구독 화면으로 가 줘"], None, [("open_page", {"page": "subscriptions"})], ()),
    ("화면", ["홈 화면으로 가 줘"], "v1", [("open_page", {"page": "home"})], ()),
    ("화면", ["꺼지는 타이머 취소해 줘"], "v1", [("set_sleep_timer", {"minutes": 0})], ()),
]


def same(want, got) -> bool:
    if want is ANY:
        return True
    if isinstance(want, re.Pattern):
        return isinstance(got, str) and bool(want.search(got))
    return got in want if isinstance(want, tuple) else got == want


def judge(case, tools: VirtualTools, answer: str) -> bool:
    _, _, _, want, words = case
    did = [c for c in tools.calls if c[0] not in READS]
    return (len(did) == len(want)
            and all(n == wn and all(same(v, args.get(k)) for k, v in wargs.items()) for (n, args), (wn, wargs) in zip(did, want))
            and (not words or any(w in answer for w in words)))


class LLM:
    """재기용 호출기. 다시 시도하지 않고, 호출마다 걸린 시간과 토큰을 남긴다. 사용자마다 하나씩 쓴다."""
    ctx = ssl.create_default_context()  # 사용자마다 새로 만들면 1,000명에서 이 프로그램이 느려진다

    def __init__(self):
        self.client = httpx.Client(verify=self.ctx, timeout=120)
        self.times, self.tokens_in, self.tokens_out = [], 0, 0

    def __call__(self, messages):
        t0 = time.perf_counter()
        r = self.client.post(**base.llm_request(messages, TOOLS))
        self.times.append(time.perf_counter() - t0)
        if r.is_error:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
        d = r.json()
        u = d.get("usage") or {}
        self.tokens_in += u.get("prompt_tokens") or 0
        self.tokens_out += u.get("completion_tokens") or 0
        return d["choices"][0]["message"]


def one(case, start: float = 0) -> dict:
    kind, says, playing, _, _ = case
    llm, tools = LLM(), VirtualTools(playing)
    ag, answer, error = Agent(tools, llm=llm, system=SYSTEM), "", None
    time.sleep(max(0, start - time.time()))  # 모두 같은 순간에 시작
    began, t0, turns, action = time.time(), time.perf_counter(), [], None
    try:
        for s in says:
            t, tools.first_action = time.perf_counter(), None
            answer = ag.say(s)
            turns.append(time.perf_counter() - t)
            if action is None and tools.first_action:
                action = tools.first_action - t
    except (RuntimeError, httpx.HTTPError, ValueError, KeyError) as e:
        error = f"{type(e).__name__}: {e}"
    finally:
        llm.client.close()
    return {"kind": kind, "says": says, "ok": not error and judge(case, tools, answer), "error": error, "answer": answer,
            "calls": tools.calls, "turns": turns, "action": action, "llm": llm.times, "tin": llm.tokens_in, "tout": llm.tokens_out,
            "total": time.perf_counter() - t0, "began": began}


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(len(xs) * p))] if xs else float("nan")


def line(name, xs):
    return f"{name}: p50 {pct(xs, .5):.1f} · p95 {pct(xs, .95):.1f} · 최대 {max(xs, default=float('nan')):.1f}초 ({len(xs)}번)"


def accuracy(repeat: int, cases=CASES) -> list[dict]:
    with ThreadPoolExecutor(10) as ex:
        rs = list(ex.map(one, cases * repeat))
    by = collections.defaultdict(list)
    for r in rs:
        by[r["kind"]].append(r["ok"])
    print(f"정확도 {sum(r['ok'] for r in rs)}/{len(rs)}")
    for k, v in by.items():
        print(f"  {k}: {sum(v)}/{len(v)}")
    for r in rs:
        if not r["ok"]:
            print(f"X {r['kind']} {' / '.join(r['says'])} → {r['error'] or r['answer']} | {r['calls']}")
    print(line("답까지", [t for r in rs for t in r["turns"]]))
    print(line("첫 동작까지", [r["action"] for r in rs if r["action"]]))
    print(line("LLM 호출 1번", [t for r in rs for t in r["llm"]]))
    print(f"문장당 LLM 호출 {sum(len(r['llm']) for r in rs) / max(1, sum(len(r['turns']) for r in rs)):.2f}번 · 토큰 입력 {sum(r['tin'] for r in rs):,} 출력 {sum(r['tout'] for r in rs):,}")
    return rs


SINGLE = [c for c in CASES if len(c[1]) == 1]


def burst(ids: list[int], start: float) -> list[dict]:
    """프로세스 하나가 맡은 사용자들. 한 프로세스로 1,000명을 보내면 이 프로그램이 약 4초를 더한다."""
    if os.getenv("FAKE_LLM"):  # 맥은 서버 하나의 대기줄이 128개라 가짜 서버도 프로세스마다 하나씩
        os.environ["LLM_BASE_URL"] = f"http://127.0.0.1:{8799 + ids[0]}"
    with ThreadPoolExecutor(len(ids)) as ex:
        return list(ex.map(lambda i: one(SINGLE[i % len(SINGLE)], start), ids))


def load(levels: list[int]) -> dict:
    out = {}
    print("동시 | 성공 | 오류 | 정답 | 전체 초 | 답까지 p50/p95/최대 | 첫 동작 p50/p95 | LLM 호출 p50/p95 | 호출/초")
    for i, n in enumerate(levels):
        if i:
            time.sleep(3 if os.getenv("FAKE_LLM") else 65)  # 분당 호출 한도가 앞 단계와 섞이지 않게
        procs = min(8, n)
        with ProcessPoolExecutor(procs) as ex:
            start = time.time() + 6  # 프로세스를 켜고 사용자를 준비할 시간
            rs = [r for part in ex.map(burst, [list(range(k, n, procs)) for k in range(procs)], [start] * procs) for r in part]
        late = max(r["began"] for r in rs) - start
        if late > .5:
            print(f"    주의: 시작이 {late:.1f}초까지 늦어졌어요")
        wall = max(r["began"] + r["total"] for r in rs) - start
        good = [r for r in rs if not r["error"]]
        done, act, calls = [r["turns"][0] for r in good], [r["action"] for r in good if r["action"]], [t for r in good for t in r["llm"]]
        errs = collections.Counter(re.sub(r"\s+", " ", r["error"])[:90] for r in rs if r["error"])
        print(f"{n} | {len(good)} | {n - len(good)} | {sum(r['ok'] for r in good)}/{len(good)} | {wall:.1f} | {pct(done, .5):.1f}/{pct(done, .95):.1f}/{max(done, default=float('nan')):.1f} | "
              f"{pct(act, .5):.1f}/{pct(act, .95):.1f} | {pct(calls, .5):.1f}/{pct(calls, .95):.1f} | {sum(len(r['llm']) for r in rs) / wall:.1f}", flush=True)
        for e, c in errs.most_common(3):
            print(f"    {c}건 {e}", flush=True)
        out[n] = {"wall": wall, "results": rs}
        if len(good) < n / 2:
            print("절반 넘게 실패해서 여기서 멈춰요")
            break
    print(f"토큰 입력 {sum(r['tin'] for v in out.values() for r in v['results']):,} 출력 {sum(r['tout'] for v in out.values() for r in v['results']):,}")
    return out


def fake_llm(port: int, delay: float = 2.0) -> None:
    """delay초 뒤에 도구 1번 → 답을 돌려주는 로컬 서버를 켠다."""
    import asyncio

    async def handle(rd, wr):
        try:
            while True:
                head = await rd.readuntil(b"\r\n\r\n")
                n = int(re.search(rb"content-length: (\d+)", head, re.I).group(1))
                last = json.loads(await rd.readexactly(n))["messages"][-1]["role"]
                await asyncio.sleep(delay)
                m = {"content": "끝"} if last == "tool" else {"tool_calls": [{"id": "c", "type": "function", "function": {
                    "name": "set_sleep_timer", "arguments": '{"minutes": 1}'}}]}
                body = json.dumps({"choices": [{"message": m}]}).encode()
                wr.write(b"HTTP/1.1 200 OK\r\ncontent-type: application/json\r\ncontent-length: %d\r\n\r\n" % len(body) + body)
                await wr.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            wr.close()

    async def main():
        srv = await asyncio.start_server(handle, "127.0.0.1", port, backlog=2048)
        await srv.serve_forever()

    asyncio.run(main())


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_NOFILE, (8192, resource.getrlimit(resource.RLIMIT_NOFILE)[1]))
    argv = sys.argv[1:]
    out = argv[argv.index("--out") + 1] if "--out" in argv else None
    mode, arg = (argv + ["", ""])[:2]
    if mode == "fake":
        import multiprocessing
        for k in range(8):
            multiprocessing.Process(target=fake_llm, args=(8799 + k,), daemon=True).start()
        time.sleep(3)
        os.environ |= {"FAKE_LLM": "1", "LLM_BASE_URL": "-", "LLM_API_KEY": "x", "LLM_MODEL": "fake"}
        result = load([int(x) for x in arg.split(",")])
    else:
        load_dotenv(HERE / ".env")
        print(f"모델 {os.getenv('LLM_MODEL')} · 도구 {len(TOOLS)}개 · 문장 {len(HELD_OUT if mode == "heldout" else CASES)}개 · {time.strftime('%Y-%m-%d %H:%M')}")
        result = accuracy(int(arg or 1), HELD_OUT if mode == "heldout" else CASES) if mode in ("accuracy", "heldout") else load([int(x) for x in arg.split(",")])
    if out:
        Path(out).write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
