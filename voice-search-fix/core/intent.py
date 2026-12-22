"""말(인식된 문장) → 명령인지 검색인지 판단하고, 명령은 나눠서 정리한다.

1단계 규칙(바로, 무료) → 판단이 안 되면 needs_llm=True. LLM 호출은 core/llm.py(기본 꺼짐).

  "볼륨 올리고 10초 뒤로 가 줘"      → command: [volume_up, seek(-10)]
  "저택의 비밀 이십일 회 틀어줘"       → search(유추 가능): series=저택의 비밀, episode=21, then=play
  "저번에 보던 거 이어서 틀어줘"      → search(유추 불가, 시청 기록으로 해결): strategy=history
  "그 뭐냐 저번에 보던 거"            → search(유추 불가): needs_llm=True
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from kiwipiepy import Kiwi

_kiwi = Kiwi()

# ---------- 한국어 숫자 ----------
_SINO = {"일": 1, "이": 2, "삼": 3, "사": 4, "오": 5, "육": 6, "칠": 7, "팔": 8, "구": 9}
_NATIVE_TENS = {"열": 10, "스물": 20, "스무": 20, "서른": 30, "마흔": 40, "쉰": 50}
_NATIVE_ONES = {"한": 1, "하나": 1, "두": 2, "둘": 2, "세": 3, "셋": 3, "네": 4, "넷": 4, "다섯": 5,
                "여섯": 6, "일곱": 7, "여덟": 8, "아홉": 9}
_NUM_WORD = r"(?:\d+|[일이삼사오육칠팔구십백]+|(?:열|스물|스무|서른|마흔|쉰)?\s?(?:한|하나|두|둘|세|셋|네|넷|다섯|여섯|일곱|여덟|아홉)|열|스물|스무|서른|마흔|쉰|첫)"


def to_int(s: str) -> int | None:
    s = s.replace(" ", "")
    if s.isdigit():
        return int(s)
    if s == "첫":
        return 1
    if s and all(ch in _SINO or ch in "십백" for ch in s):  # 이십일, 십오, 백
        total, cur = 0, 0
        for ch in s:
            if ch in _SINO:
                cur = _SINO[ch]
            else:
                total += (cur or 1) * (10 if ch == "십" else 100)
                cur = 0
        return total + cur
    for tens, tv in _NATIVE_TENS.items():  # 스물한, 열두, 서른
        if s.startswith(tens):
            rest = s[len(tens):]
            return tv + (_NATIVE_ONES.get(rest, 0) if rest else 0) if (not rest or rest in _NATIVE_ONES) else None
    return _NATIVE_ONES.get(s)


# ---------- 결과 형식 ----------
@dataclass
class Command:
    name: str
    args: dict = field(default_factory=dict)


@dataclass
class SearchIntent:
    query: str                      # 검색에 넣을 정리된 문장
    inferable: bool                 # 무엇을 찾는지 말에서 알 수 있나
    strategy: str                   # search | history | llm
    then: str = "list"              # list(목록 읽기) | play(1위 바로 재생)
    slots: dict = field(default_factory=dict)  # series, episode, live, history


@dataclass
class Intent:
    text: str
    type: str                       # command | search | mixed | unknown
    commands: list[Command] = field(default_factory=list)
    search: SearchIntent | None = None
    needs_llm: bool = False
    reason: str = ""
    say: str = ""                   # 화면 낭독기·TTS로 알려 줄 확인 문장
    engine: str = "rules"

    def to_dict(self) -> dict:
        return asdict(self)


# ---------- 말 사전 ----------
_FILLERS = r"(?:음+|어+|아+|저기요?|있잖아|그러니까|좀|한번|한 번)"
_VAGUE = r"(?:그\s?뭐냐|뭐더라|뭐였지|뭐였더라|그거|그것|거기\s?나오는|제목이?\s?기억)"
_HISTORY = r"(?:저번에|지난번에|아까|어제|전에|최근에|보던|봤던|보다\s?만|이어서|이어 보기)"
_PLAY_VERB = r"(?:틀어\s?(?:줘|주세요|봐)?|재생\s?(?:해\s?(?:줘|주세요)?)?|보여\s?(?:줘|주세요)?|들려\s?(?:줘|주세요)?|켜\s?(?:줘|주세요))"
_FIND_VERB = r"(?:찾아\s?(?:줘|주세요|봐)?|검색\s?(?:해\s?(?:줘|주세요)?)?|뭐\s?있어|있어\??|알려\s?(?:줘|주세요))"
_TAIL = r"(?:줘|주세요|해\s?줘|해|요|봐)?"

_CMD_RULES: list[tuple[str, str, callable]] = []


def _rule(pattern: str):
    def deco(fn):
        _CMD_RULES.append((pattern, fn.__name__, fn))
        return fn
    return deco


@_rule(rf"^(?:(?P<mm>{_NUM_WORD})\s?분\s?)?(?P<n>{_NUM_WORD})\s?(?P<u>초|분)\s?(?:만\s?)?(?:더\s?)?(?P<d>앞으로|뒤로|전으로|후로|건너뛰|넘겨|되감)")
def seek(m):
    n = to_int(m["n"]) or 10
    sec = n * (60 if m["u"] == "분" else 1) + (to_int(m["mm"]) or 0 if m["mm"] else 0) * 60
    return Command("seek", {"seconds": -sec if m["d"] in ("뒤로", "전으로", "되감") else sec})


@_rule(r"^(?:빨리\s?감기|앞으로\s?(?:넘겨|감아))")
def seek_fwd(m):
    return Command("seek", {"seconds": 10})


@_rule(r"^(?:되감기|뒤로\s?(?:감아|돌려))")
def seek_back(m):
    return Command("seek", {"seconds": -10})


@_rule(r"^(?:볼륨|소리|음량)\s?(?:을|를)?\s?(?:좀|더|조금)?\s?(?:크게|키워|올려|높여|업)")
def volume_up(m):
    return Command("volume", {"step": 1})


@_rule(r"^(?:볼륨|소리|음량)\s?(?:을|를)?\s?(?:좀|더|조금)?\s?(?:작게|줄여|내려|낮춰|다운)")
def volume_down(m):
    return Command("volume", {"step": -1})


@_rule(r"^(?:음소거(?!\s?(?:해제|풀어|꺼))|소리\s?(?:꺼|끄|없애)|조용히)")
def mute(m):
    return Command("mute", {"on": True})


@_rule(r"^(?:음소거\s?(?:해제|풀어|꺼)|소리\s?(?:켜|다시))")
def unmute(m):
    return Command("mute", {"on": False})


@_rule(r"^(?:화면\s?)?(?P<t>해설|자막|전체\s?화면)\s?(?:을|를)?\s?(?P<v>켜|켜줘|켜 줘|틀어|보여|해|꺼|끄|없애|나가|닫아)")
def toggle(m):
    target = {"해설": "description", "자막": "subtitle"}.get(m["t"].replace(" ", ""), "fullscreen")
    return Command(target, {"on": m["v"] not in ("꺼", "끄", "없애", "나가", "닫아")})


@_rule(rf"^(?:재생\s?속도\s?)?(?P<x>\d(?:\.\d+)?|{_NUM_WORD})(?:\s?(?:점|쩜)\s?(?P<y>[일이삼사오육칠팔구]+|\d+))?\s?(?:배속|배(?=\s|$|로))(?:으로|로)?")
def speed(m):
    x = float(m["x"]) if re.fullmatch(r"[\d.]+", m["x"]) else to_int(m["x"]) or 1
    y = "".join(str(_SINO.get(c, c)) for c in m["y"] or "")  # '일 점 이오' = 1.25
    return Command("speed", {"rate": float(f"{x:g}.{y}") if y else float(x)})


@_rule(r"^(?:더\s?)?(?P<d>빠르게|느리게)")
def speed_step(m):
    return Command("speed", {"step": 0.25 if m["d"] == "빠르게" else -0.25})


@_rule(rf"^(?P<n>{_NUM_WORD})\s?번째\s?(?:거|것|꺼|영상|결과)?\s?(?P<v>{_PLAY_VERB}|선택|골라|읽어)?")
def select(m):
    return Command("select", {"index": to_int(m["n"]) or 1, "play": bool(m["v"]) and not m["v"].startswith(("선택", "골라", "읽어"))})


@_rule(r"^(?:다음\s?(?:영상|거|화|회|편)|다음으로)")
def next_video(m):
    return Command("next", {})


@_rule(r"^(?:이전\s?(?:영상|거)|전\s?영상)")
def prev_video(m):
    return Command("prev", {})


@_rule(r"^(?:결과\s?(?:다시\s?)?읽어|다시\s?읽어)")
def read_results(m):
    return Command("read_results", {})


@_rule(r"^(?:도움말|뭐\s?할\s?수\s?있어|명령어?\s?(?:알려|뭐))")
def help_(m):
    return Command("help", {})


@_rule(rf"^(?:다시\s?)?(?:재생|틀어|계속|플레이){_TAIL}$")
def play(m):
    return Command("play", {})


@_rule(rf"^(?:잠깐\s?|일시\s?)?(?:멈춰|정지|멈춤|스톱|그만|일시정지){_TAIL}$")
def pause(m):
    return Command("pause", {})


# ---------- 문장 나누기 ----------
_SPLIT_WORDS = re.compile(r"\s*(?:,|(?<!\d)\.|\.(?!\d)|그리고|그 다음에|그다음에|그 다음|다음에|그러고 나서|그리고 나서)\s*")


def _split(text: str) -> list[str]:
    """'올리고', '멈추고'처럼 동사+고(EC)에서 자르고, '그리고'·쉼표로도 자른다."""
    parts = []
    for chunk in _SPLIT_WORDS.split(text):
        cut, last = [], 0
        toks = _kiwi.tokenize(chunk)
        for i, t in enumerate(toks):
            if t.tag == "EC" and t.form in ("고", "고서") and i and toks[i - 1].tag in ("VV", "VX", "VA", "XSV"):
                cut.append(chunk[last:t.start + t.len])
                last = t.start + t.len
        cut.append(chunk[last:])
        parts += [p.strip() for p in cut if p.strip()]
    return parts


def _verb_base(clause: str) -> str:
    """'올리고' → '올려' 처럼 이어지는 꼴을 명령 꼴로 바꿔 규칙에 맞춘다."""
    return re.sub(r"(올리|높이|키우|내리|줄이|낮추|멈추|켜|끄|틀|넘기|돌리|감|가)고(서)?$",
                  lambda m: {"올리": "올려", "높이": "높여", "키우": "키워", "내리": "내려", "줄이": "줄여", "낮추": "낮춰",
                             "멈추": "멈춰", "켜": "켜", "끄": "꺼", "틀": "틀어", "넘기": "넘겨", "돌리": "돌려", "감": "감아", "가": "가"}[m[1]],
                  clause.strip())


_END = re.compile(rf"^(?:(?:가|가\s?줘|돌려|넘겨)?\s?{_TAIL}|{_PLAY_VERB}|{_FIND_VERB})(?=\s|$)")


def _match_commands(clause: str) -> list[Command] | None:
    """절 전체가 명령들로만 이뤄졌으면 명령 목록, 아니면 None('10초 앞으로 10초 더 앞으로'처럼 붙은 명령도 나눔)."""
    c = re.sub(rf"^{_FILLERS}\s+", "", _verb_base(clause))
    out: list[Command] = []
    while c:
        for pattern, _, fn in _CMD_RULES:
            m = re.search(pattern, c)
            if m:
                out.append(fn(m))
                c = c[m.end():].strip()
                e = _END.match(c)
                if e:
                    c = c[e.end():].strip()
                c = re.sub(rf"^{_FILLERS}\s+", "", c)
                break
        else:
            return None  # 명령이 아닌 말이 남음(예: '소리 꺼진 영상')
    return out or None


# ---------- 검색 ----------
_EPISODE = re.compile(rf"(?!\s*(?:한|두|세|네)\s?편)(?P<n>{_NUM_WORD}|마지막|최신)\s?(?:회|화|편|부|번째\s?(?:회|화|편|이야기)?)(?:차)?(?![가-힣])")  # 뒤에 글자가 붙으면 회차가 아님('이 부르는'≠2부), '영화 한 편'은 세는 말


def _search_from(clause: str) -> SearchIntent:
    s = clause
    then = "play" if re.search(_PLAY_VERB, s) else "list"
    vague = bool(re.search(_VAGUE, s))
    history = bool(re.search(_HISTORY, s))
    live = bool(re.search(r"라이브|생방송|실시간\s?방송|방송\s?중", s))
    content = re.sub(_PLAY_VERB + "|" + _FIND_VERB, " ", s)
    content = re.sub(_VAGUE + "|" + _HISTORY, " ", content)
    content = re.sub(rf"(?:^|\s){_FILLERS}(?=\s|$)", " ", content)
    content = re.sub(r"(?:^|\s)(?:거|것|꺼|영상|동영상|지금|좀|뭐|있는|나오는?)(?=\s|$)", " ", content)
    content = re.sub(r"^(?:그|저|이)\s", "", re.sub(r"\s+", " ", content).strip(" ?."))
    slots: dict = {}
    if live:
        slots["live"] = True
    if history:
        slots["history"] = True
    m = _EPISODE.search(content)
    if m:
        series = content[:m.start()].strip()
        ep = m["n"]
        slots["episode"] = ep if ep in ("마지막", "최신") else to_int(ep)
        if series:
            slots["series"] = series
            content = f"{series} {slots['episode']}회" if isinstance(slots["episode"], int) else f"{series} {ep} 회"
    content = re.sub(r"라이브|생방송", "", content).strip() if live and not content.replace("라이브", "").strip() else content

    if vague or content in ("볼륨", "소리", "음량", "자막", "해설", "속도", "화면", "전체 화면"):  # 덜 끝난 명령도 애매함
        return SearchIntent(content, False, "llm", then, slots)
    if not content:
        if history:
            return SearchIntent("", False, "history", then, slots)
        if live:
            return SearchIntent("", True, "search", "list", slots)
        return SearchIntent("", False, "llm", then, slots)
    return SearchIntent(content, True, "search", then, slots)


# ---------- 명령 정리 ----------
def tidy(cmds: list[Command]) -> list[Command]:
    """이어진 같은 명령을 합친다: 탐색 초는 더하고, 볼륨 단계도 더하고, 켜기/끄기는 마지막 것만, 0이 되면 뺀다."""
    out: list[Command] = []
    for c in cmds:
        prev = out[-1] if out else None
        if prev and prev.name == c.name:
            if c.name == "seek":
                prev.args["seconds"] += c.args["seconds"]
                continue
            if c.name == "volume":
                prev.args["step"] += c.args["step"]
                continue
            if c.name == "speed" and "step" in c.args and "step" in prev.args:
                prev.args["step"] += c.args["step"]
                continue
            if "on" in c.args or c.name in ("play", "pause", "help", "read_results"):
                out[-1] = c
                continue
        out.append(Command(c.name, dict(c.args)))
    return [c for c in out if not (c.name == "seek" and c.args["seconds"] == 0) and not (c.name == "volume" and c.args["step"] == 0)]


def _obj(word: str) -> str:
    """받침에 맞춰 을/를."""
    ch = word.rstrip('"')[-1:] or "가"
    has_batchim = "가" <= ch <= "힣" and (ord(ch) - 0xAC00) % 28 != 0
    return word + ("을" if has_batchim or ch.isdigit() and ch in "013678" else "를")


def _say_command(c: Command) -> tuple[str, str]:
    """(이어지는 꼴, 끝나는 꼴): '볼륨을 올리고' / '볼륨을 올립니다'."""
    a = c.args
    if c.name == "seek":
        sec = abs(a["seconds"])
        amt = f"{sec // 60}분" if sec >= 60 and sec % 60 == 0 else f"{sec}초"
        d = "앞으로" if a["seconds"] > 0 else "뒤로"
        return f"{amt} {d} 가고", f"{amt} {d} 갑니다"
    if c.name == "volume":
        n, up = abs(a["step"]), a["step"] > 0
        w = f"볼륨을 {n}단계 " if n > 1 else "볼륨을 "
        return w + ("올리고" if up else "내리고"), w + ("올립니다" if up else "내립니다")
    names = {"description": "음성 해설을", "subtitle": "자막을", "fullscreen": "전체 화면을", "mute": "음소거를"}
    if c.name in names:
        return f"{names[c.name]} {'켜고' if a['on'] else '끄고'}", f"{names[c.name]} {'켭니다' if a['on'] else '끕니다'}"
    if c.name == "speed":
        if "rate" in a:
            return f"{a['rate']:g}배속으로 바꾸고", f"{a['rate']:g}배속으로 바꿉니다"
        w = f"재생 속도를 {'빠르게' if a['step'] > 0 else '느리게'} "
        return w + "하고", w + "합니다"
    if c.name == "select":
        w = f"{'첫' if a['index'] == 1 else a['index']} 번째 결과를 "
        return w + ("재생하고" if a["play"] else "고르고"), w + ("재생합니다" if a["play"] else "고릅니다")
    simple = {"play": ("재생하고", "재생합니다"), "pause": ("멈추고", "멈춥니다"), "next": ("다음 영상으로 가고", "다음 영상으로 갑니다"),
              "prev": ("이전 영상으로 가고", "이전 영상으로 갑니다"), "help": ("도움말을 읽고", "도움말을 읽어 드립니다"),
              "read_results": ("결과를 다시 읽고", "결과를 다시 읽어 드립니다")}
    return simple.get(c.name, (c.name, c.name))


def _say(it: Intent) -> str:
    parts = [_say_command(c) for c in it.commands]
    s = it.search
    if s:
        if s.strategy == "search":
            what = _obj(f'"{s.query}"') if s.query else "지금 하는 라이브를"
            parts.append((f"{what} 찾고", f"{what} 찾아 {'바로 재생합니다' if s.then == 'play' else '목록을 읽어 드립니다'}"))
        elif s.strategy == "history":
            parts.append(("최근 본 영상을 찾고", "최근 본 영상을 " + ("이어서 재생합니다" if s.then == "play" else "찾아 드립니다")))
        else:
            parts.append(("", "무엇을 찾으시는지 알아보고 있습니다"))
    if not parts:
        return "잘 듣지 못했습니다. 다시 말씀해 주세요."
    return ", ".join(p[0] for p in parts[:-1] if p[0]) + (", " if len(parts) > 1 else "") + parts[-1][1] + "."


# ---------- 입구 ----------
def parse(text: str) -> Intent:
    text = (text or "").strip()
    cmds: list[Command] = []
    search_clauses: list[str] = []
    for clause in _split(text):
        found = _match_commands(clause)
        if found:
            cmds += found
        else:
            search_clauses.append(clause)
    search = _search_from(" ".join(search_clauses)) if search_clauses else None
    if search and search.strategy == "llm" and not search.query and not search.slots and cmds:
        search = None  # 명령 사이의 군말('음', '좀')은 버린다
    had_cmds = bool(cmds)
    cmds = tidy(cmds)
    kind = "mixed" if had_cmds and search else "command" if had_cmds else "search" if search else "unknown"
    needs = kind == "unknown" or bool(search and search.strategy == "llm")
    reason = ("말에 명령도 검색어도 없어요" if kind == "unknown"
              else "무엇을 찾는지 말에 없어요(시청 기록·LLM 필요)" if needs
              else "시청 기록에서 찾으면 돼요" if search and search.strategy == "history"
              else "규칙으로 판단했어요")
    it = Intent(text, kind, cmds, search, needs, reason)
    it.say = _say(it) if cmds or search or not had_cmds else "서로 반대 명령이라 바뀌는 것이 없습니다."
    return it
