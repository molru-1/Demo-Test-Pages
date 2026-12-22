"""LLM 없이 처리하는 말. 알아듣는 말과 답은 agent_rules.json에 있고, 여기는 계산이 필요한 것만 있다.

말 전체가 규칙과 맞고 대상이 하나로 정해질 때만 처리한다. 조금이라도 애매하면 None이고 LLM이 맡는다.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from core.intent import _EPISODE, _FILLERS, _HISTORY, _NUM_WORD, _VAGUE, _kiwi, _split, _verb_base, parse, to_int
from core.search import find_episode

_DATA = json.loads((Path(__file__).parent / "agent_rules.json").read_text(encoding="utf-8"))
_SLOTS = {"{말?}": "(?P<x>.*?)", "{말}": "(?P<x>.+?)", "{수}": f"(?P<n>{_NUM_WORD})", "{시}": f"(?P<h>{_NUM_WORD})",
          "{돈}": r"(?P<won>(?:[\d,일이삼사오육칠팔구십백천만]|\s)+?)"}


def _compile(pattern: str) -> re.Pattern:
    for _ in range(3):  # 낱말 묶음 안에 다른 묶음이 들어갈 수 있다
        for k, v in _DATA["words"].items():
            pattern = pattern.replace(k, v)
    pattern = pattern.replace(" ", r"\s?")
    for k, v in _SLOTS.items():
        pattern = pattern.replace(k, v)
    return re.compile(pattern)


RULES = [r | {"re": [_compile(p) for p in r["match"]]} for r in _DATA["rules"]]
NOT_PLAYING = "지금 재생 중인 영상이 없어요."
_ENDINGS = {"누르": "눌러", "하": "해", "넣": "넣어", "찾": "찾아", "읽": "읽어", "맞추": "맞춰", "열": "열어"}
_ANY_VIDEO = {"영상", "동영상", "거", "것", "하나", "라이브", "생방송", "방송"}  # 무엇인지 말해 주지 않는 말
# 이 말만으로는 어느 영상인지 정할 수 없다
_GENRE = {"영화", "드라마", "음악", "노래", "예능", "뉴스", "요리", "운동", "여행", "게임", "스포츠", "강의", "소리", "공부", "산책", "이야기"}
_PARTICLE = r"(?:을|를|이|가|은|는|의|와|과|에|에서|으로|로|도|들)?"
_NOT_A_TITLE = re.compile(r"배속|속도|구독|채널|댓글|채팅|목록|화면|해설|자막|말고|빼고")


def flat(s: str) -> str:
    return "".join(s.lower().split())


def won(s: str) -> int:
    """'이만 오천', '5,000', '3만 5천' → 원."""
    total = section = num = 0
    for t in re.findall(r"\d+|[일이삼사오육칠팔구십백천만]", s.replace(",", "")):
        if t in "십백천":
            section, num = section + (num or 1) * {"십": 10, "백": 100, "천": 1000}[t], 0
        elif t == "만":
            total, section, num = total + (section + num or 1) * 10000, 0, 0
        else:
            num = int(t) if t.isdigit() else "일이삼사오육칠팔구".index(t) + 1
    return total + section + num


class Turn:
    """말 한마디를 처리하는 동안의 상태."""

    def __init__(self, tools, read, found):
        self.tools, self.read, self.playing = tools, read, tools.playing
        self.found, self.listed = found, []  # 바로 앞 답에서 / 이번 답에서 읽어 준 영상

    def video(self, vid: str | None = None) -> dict:
        return self.tools.videos[vid or self.playing] | {"video_id": vid or self.playing}

    def has(self, tool: str | None) -> bool:
        return not tool or hasattr(self.tools, "do_" + tool)

    # ---------- 영상 하나 정하기 ----------
    def episode(self, x: str) -> tuple[list[str], bool] | None:
        """'작품 21회' → (맞는 영상, 아는 작품인가). 작품 이름이 정확할 때만."""
        m = _EPISODE.search(x)
        if not m or x[m.end():].replace("영상", "").strip():
            return None
        series = flat(x[:m.start()])
        if series not in {flat(v.get("series_title") or "") for v in self.tools.videos.values()} - {""}:
            return None
        return [h.video_id for h in find_episode(list(self.tools.videos.values()), x)[0] or []], True

    def matches(self, x: str, videos: list[dict], tags: bool = False) -> list[str]:
        """말한 낱말이 제목이나 채널에 모두 있는 영상. 라이브라고 하지 않았으면 라이브는 뒤로 뺀다."""
        words = [w for w in re.findall(r"\w+", x.lower()) if w not in _ANY_VIDEO]
        if not words or (not tags and set(words) <= _GENRE):
            return []
        if len(words) == 1 and any(k.tag[0] in "VMJE" for k in _kiwi.tokenize(words[0])):
            return []  # '신나는 거'는 제목이 아니라 느낌이다
        out = []
        for v in videos:
            v = self.tools.videos.get(v["video_id"], {}) | v
            text = re.findall(r"\w+", f"{v['title']} {v.get('channel', '')}".lower())
            extra = {t.lower() for t in v.get("tags") or []} if tags else set()
            if all(w in extra or any(re.fullmatch(re.escape(w) + _PARTICLE, t) for t in text) for w in words):
                out.append(v)
        if "라이브" not in x and "생방송" not in x:
            out = [v for v in out if "라이브" not in v["title"]] or out
        return [v["video_id"] for v in out]

    def search(self, x: str) -> list[str] | None:
        """찾아서 말과 정확히 맞는 것만. 찾을 말이 아니면 None."""
        if _NOT_A_TITLE.search(x) or re.search(_VAGUE + "|" + _HISTORY, x):
            return None
        if ep := self.episode(x):
            return ep[0]
        if "라이브" in x and self.has("get_live_streams"):
            out = self.read("get_live_streams", {})
        else:
            s = parse(x).search
            if not s or not s.inferable or not s.query:
                return None
            out = self.read("search_videos", {"query": s.query})
        return self.matches(x, out.get("results", []))


# ---------- 계산이 필요한 규칙. (부를 도구들, 답) 또는 None ----------
def _say(rule, **kw) -> str:
    return rule["say"].format(**kw).replace("채널 채널", "채널")  # 이름이 '드라마채널'인 채널


def _titles(t: Turn, ids: list[str]) -> str:
    return ", ".join(t.video(i)["title"] for i in ids)


def _start(t: Turn, rule, vid: str, start: int | None = None):
    t.playing = vid
    return [("play_video", {"video_id": vid} | ({} if start is None else {"start_seconds": start}))], _say(rule, **t.video(vid))


def do_write(t, rule, m, text):
    x = m["x"].strip(" \"'")
    # 남에게 보이는 글이라 어디까지가 쓸 말인지 분명할 때만: '좋아요 누르고 …라고', '이 영상에 …라고', '고양이라고'
    if len(_split(text)) > 1 or text.count("라고") > 1 or x.endswith("이") or re.match(r"(?:(?:이|그|저|지금)\s)*\S*(?:에|에다|에다가|한테|에게|께)\s", x):
        return None
    return [(rule["tool"], {"text": x})], _say(rule, x=x)


def do_donate(t, rule, m, text):
    n = won(m["won"])
    return ([("donate", {"amount_won": n})], _say(rule, won=f"{n:,}")) if n else None


def do_timer(t, rule, m, text):
    h, n = (to_int(m[k]) if m[k] else 0 for k in ("h", "n"))
    minutes = None if h is None or n is None else h * 60 + n + (30 if m["half"] else 0)
    return ([(rule["tool"], {"minutes": minutes})], _say(rule, minutes=minutes)) if minutes else None  # 0은 '취소'라는 뜻


def do_channel(t, rule, m, text):
    out = t.read("search_channels", {"query": m["x"].strip()})
    names = [c for c in out.get("channels", []) if flat(c) == flat(m["x"])]
    return ([(rule["tool"], {"channel": names[0], "on": rule["on"]})], _say(rule, channel=names[0])) if len(names) == 1 else None


def do_read(t, rule, m, text):
    out = t.read(rule["tool"], {})
    if "error" in out:
        return None
    items = next((v for v in out.values() if isinstance(v, list)), None)
    if items is None:
        return [], _say(rule, **out)
    t.listed = [i["video_id"] for i in items if isinstance(i, dict)]
    names = ", ".join(i["title"] if isinstance(i, dict) else i for i in items)
    return [], rule["say"].format(items=names, count=len(items)) if items else rule["empty"]


def _last(t: Turn, tool: str, key: str, default: float, **same) -> float:
    return next((a[key] for n, a in reversed(t.tools.calls) if n == tool and all(a.get(k) == v for k, v in same.items())), default)


def do_reading(t, rule, m, text):
    rate = min(3, max(.5, _last(t, rule["tool"], "rate", 1) + rule["by"]))
    return [(rule["tool"], {"rate": rate})], _say(rule, rate=f"{rate:g}")


def do_volume(t, rule, m, text):
    n = to_int(m["n"])
    return ([("control_player", {"action": "volume", "value": n * rule["by"]})], _say(rule, n=n)) if n else None


def do_restart(t, rule, m, text):
    return _start(t, rule, t.playing, 0)


def do_resume(t, rule, m, text):
    """'틀어줘'만으로는 무엇인지 모른다. 방금 멈춘 것이 아니면 다음 규칙으로 넘긴다."""
    last = t.tools.calls[-1:]
    return ([("control_player", {"action": "play"})], _say(rule)) if last == [("control_player", {"action": "pause"})] and not t.found else None


def do_next_episode(t, rule, m, text):
    now = t.video()
    if not now.get("series_title") or not isinstance(now.get("episode"), int):
        return None
    same = {v["episode"]: i for i, v in t.tools.videos.items() if v.get("series_title") == now["series_title"] and v.get("episode") is not None}
    vid = same.get(now["episode"] + rule["by"])
    return _start(t, rule, vid) if vid else ([], rule["empty"])


def do_that_one(t, rule, m, text):
    n = to_int(m["n"]) if m.groupdict().get("n") else 1 if len(t.found) == 1 else 0
    return _start(t, rule, t.found[n - 1]) if n and n <= len(t.found) else None


def do_save(t, rule, m, text):
    hits = t.search(m["x"])
    return ([("add_to_playlist", {"video_id": hits[0]})], _say(rule, **t.video(hits[0]))) if hits and len(hits) == 1 else None


def do_history(t, rule, m, text):
    seen = t.read("get_history", {}).get("history", [])
    ids = t.matches(m["x"], seen, tags=True)
    if not set(re.findall(r"\w+", m["x"])) - _ANY_VIDEO:  # '보던 거 이어서'는 가장 최근 것
        ids = [h["video_id"] for h in seen[:1]]
    at = {h["video_id"]: h["stopped_at_seconds"] for h in seen}
    return _start(t, rule, ids[0], at[ids[0]]) if len(ids) == 1 else None


def do_about(t, rule, m, text):
    ep = t.episode(m["x"])
    return ([], _say(rule, **t.video(ep[0][0]))) if ep and len(ep[0]) == 1 else None


def do_play(t, rule, m, text):
    hits = t.search(m["x"])
    if hits == [] and t.episode(m["x"]):
        return [], "그 회차는 없어요."
    return _start(t, rule, hits[0]) if hits and len(hits) == 1 else None


def do_find(t, rule, m, text):
    hits = t.search(m["x"])
    if hits == [] and t.episode(m["x"]):
        return [], "그 회차는 없어요."
    t.listed = (hits or [])[:3]
    return ([], _say(rule, count=len(t.listed), items=_titles(t, t.listed))) if hits else None


# ---------- 조작 명령(core/intent.py) ----------
def _commands(t: Turn, text: str):
    it = parse(text)
    if it.type != "command" or not it.commands:
        return None
    calls = []
    for c in it.commands:
        a = c.args
        if c.name in ("subtitle", "description"):
            args = {"action": f"{c.name}_{'on' if a['on'] else 'off'}"}
        elif c.name == "mute":
            args = {"action": "mute" if a["on"] else "unmute"}
        elif c.name == "pause":
            args = {"action": "pause"}
        elif c.name in ("seek", "volume"):
            args = {"action": c.name, "value": next(iter(a.values()))}
        elif c.name == "speed":
            if "step" in a and t.tools.calls[-1:] and t.tools.calls[-1][0] == "set_reading_speed":
                return None  # 읽는 속도를 말하는지 영상 배속을 말하는지 모른다
            rate = a["rate"] if "rate" in a else _last(t, "control_player", "value", 1, action="speed") + a["step"]
            if not .25 <= rate <= 4:
                return None
            args = {"action": "speed", "value": rate}
        else:  # '틀어줘'·'다음 거'는 앞에서 한 말을 알아야 한다
            return None
        calls.append(("control_player", args))
    return (calls, it.say) if t.playing else ([], NOT_PLAYING)


def _apply(t: Turn, text: str, whole: bool):
    for rule in RULES:
        if bool(rule.get("whole")) != whole or not t.has(rule["tool"]):
            continue
        m = next((m for p in rule["re"] if (m := p.fullmatch(text))), None)
        if not m:
            continue
        if rule.get("playing") and not t.playing:
            if rule.get("do") == "resume":
                continue
            return [], NOT_PLAYING
        if "do" in rule:
            done = globals()["do_" + rule["do"]](t, rule, m, text)
            if done is None and rule["do"] == "resume":
                continue
            return done
        now = t.video() if t.playing else {}
        args = {k: v.format(**now) if isinstance(v, str) else v for k, v in rule.get("args", {}).items()}
        return [(rule["tool"], args)] if rule["tool"] else [], _say(rule, **now)
    return None


_SAY = {r["do"]: r["say"] for r in RULES if r.get("do") in ("play", "history")}
_JUST_PLAY = _compile("{말} {재생}")
# 재생 말고 다른 부탁이 섞였을 수 있는 말
_MORE = re.compile(r"볼륨|음량|음소거|자막|해설|배속|속도|구독|좋아요|댓글|채팅|목록|타이머|뒤에|후에|이따|크게|작게|소리로|빠르게|느리게|천천히|조용히|알려|말해|읽어")


def after_play(text: str, tools, calls: list[dict]) -> str | None:
    """영상 하나 트는 것이 전부인 말이면, LLM이 고른 영상을 튼 뒤 읽어 줄 답. 확실하지 않으면 None이고 LLM이 이어서 한다."""
    m = _JUST_PLAY.fullmatch(_clean(text))
    if len(calls) != 1 or calls[0]["function"]["name"] != "play_video" or not m or _MORE.search(m["x"]):
        return None
    if any(k.tag == "EC" for k in _kiwi.tokenize(m["x"].replace("말고", ""))) or parse(text).commands:
        return None  # '틀어서 …', '틀면서 …', '틀었다가 …'
    start = json.loads(calls[0]["function"]["arguments"]).get("start_seconds")
    return _SAY["history" if start else "play"].format(**tools.videos[tools.playing])


def _clean(text: str) -> str:
    text = re.sub(rf"^(?:{_FILLERS}\s+)+", "", re.sub(r"\s+", " ", text).strip(" .!?~"))
    return re.sub(r"\s좀(?=\s|$)", "", text)


def _clauses(text: str) -> list[str]:
    parts: list[str] = []
    for p in _split(text):
        if parts and p.startswith("있"):  # '보고 있지'는 두 가지 일이 아니다
            parts[-1] += " " + p
        else:
            parts.append(p)
    return parts


def quick(text: str, tools, read=None, found=()) -> tuple[list[tuple[str, dict]], str, list[str]] | None:
    """(부를 도구들, 할 답, 답에서 읽어 준 영상들). LLM이 맡아야 하면 None."""
    t = Turn(tools, read or tools.run, list(found))
    text = text.strip(" .!?~")
    if done := _apply(t, text, True) or _commands(t, _clean(text)):
        return *done, []
    calls, says = [], []
    for clause in _clauses(_clean(text)):  # 하나라도 모르면 전부 LLM에 맡긴다. 반만 하면 안 된다
        clause = re.sub(rf"({'|'.join(_ENDINGS)})고$", lambda m: _ENDINGS[m[1]], _verb_base(_clean(clause)))
        done = _commands(t, clause) or _apply(t, clause, False)
        if done is None:
            return None
        calls += done[0]
        says.append(done[1])
    return (calls, " ".join(dict.fromkeys(says)), t.listed) if says else None
