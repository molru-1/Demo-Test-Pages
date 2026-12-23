"""명령·검색 판단 규칙 시험."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.intent import COMMAND_RULES, _verb_base, parse, to_int  # noqa: E402


def cmds(text):
    return [(c.name, c.args) for c in parse(text).commands]


@pytest.mark.parametrize("s, n", [("21", 21), ("이십일", 21), ("십오", 15), ("스물한", 21), ("열두", 12), ("첫", 1), ("백", 100), ("서른", 30)])
def test_numbers(s, n):
    assert to_int(s) == n


@pytest.mark.parametrize("text, expected", [
    ("멈춰", [("pause", {})]),
    ("재생", [("play", {})]),
    ("10초 앞으로", [("seek", {"seconds": 10})]),
    ("1분 뒤로", [("seek", {"seconds": -60})]),
    ("볼륨 올리고 10초 뒤로 가 줘", [("volume", {"step": 1}), ("seek", {"seconds": -10})]),
    ("10초 앞으로 10초 더 앞으로", [("seek", {"seconds": 20})]),          # 붙은 명령 나누고 합치기
    ("볼륨 올려 볼륨 더 올려", [("volume", {"step": 2})]),
    ("해설 켜고 자막 꺼 줘", [("description", {"on": True}), ("subtitle", {"on": False})]),
    ("해설 켜고 해설 꺼", [("description", {"on": False})]),               # 같은 대상은 마지막 것만
    ("멈추고 해설 꺼", [("pause", {}), ("description", {"on": False})]),
    ("1.5배속", [("speed", {"rate": 1.5})]),
    ("자막 켜 줘 그리고 2배속", [("subtitle", {"on": True}), ("speed", {"rate": 2.0})]),
    ("첫 번째 거 틀어줘", [("select", {"index": 1, "play": True})]),
    ("음소거 해 줘", [("mute", {"on": True})]),
    ("다음 영상", [("next", {})]),
])
def test_commands(text, expected):
    it = parse(text)
    assert it.type == "command" and not it.needs_llm
    assert cmds(text) == expected


@pytest.mark.parametrize("text, query, episode", [
    ("저택의 비밀 21회 찾아 줘", "저택의 비밀 21회", 21),
    ("저택의 비밀 이십일 회 틀어줘", "저택의 비밀 21회", 21),
    ("저택의 비밀 스물한 번째 보여 줘", "저택의 비밀 21회", 21),
    ("닥터 하늘 십오 화", "닥터 하늘 15회", 15),
    ("저택의 비밀 1화 보여 줘", "저택의 비밀 1회", 1),
])
def test_episode_search_is_inferable(text, query, episode):
    it = parse(text)
    assert it.type == "search" and it.search.inferable and not it.needs_llm
    assert it.search.query == query and it.search.slots["episode"] == episode


def test_number_inside_words_is_not_episode():
    it = parse("애들이 부르는 노래")  # '이 부'를 2부로 읽으면 안 됨
    assert it.search.query == "애들이 부르는 노래" and "episode" not in it.search.slots


def test_search_then_play_vs_list():
    assert parse("집밥연구소 김장 영상 틀어줘").search.then == "play"
    assert parse("요리 영상 찾아 줘").search.then == "list"
    assert parse("바다 소리 들려줘").search.query == "바다 소리"   # '소리'가 볼륨 명령으로 잘못 잡히지 않음


def test_not_inferable_needs_llm():
    it = parse("그 뭐냐 저번에 보던 거")
    assert it.type == "search" and not it.search.inferable and it.needs_llm and it.search.slots.get("history")


def test_history_only_uses_watch_history_without_llm():
    it = parse("저번에 보던 거 이어서 틀어줘")
    assert not it.search.inferable and it.search.strategy == "history" and not it.needs_llm


def test_mixed_command_and_search():
    it = parse("소리 줄이고 저택의 비밀 1화 틀어 줘")
    assert it.type == "mixed" and cmds("소리 줄이고 저택의 비밀 1화 틀어 줘") == [("volume", {"step": -1})]
    assert it.search.query == "저택의 비밀 1회"


def test_unfinished_or_empty_needs_llm():
    assert parse("볼륨").needs_llm
    assert parse("음 그러니까 좀").needs_llm


def test_opposite_moves_cancel():
    it = parse("10초 앞으로 가고 10초 뒤로 가")
    assert it.type == "command" and it.commands == [] and "바뀌는 것이 없습니다" in it.say


def test_say_sentence():
    assert parse("볼륨 올리고 10초 뒤로 가 줘").say == "볼륨을 올리고, 10초 뒤로 갑니다."
    assert parse("저택의 비밀 1화 틀어 줘").say == '"저택의 비밀 1회"를 찾아 바로 재생합니다.'


def test_llm_fallback_parses_json(monkeypatch):
    """LLM 경로: 가짜 응답으로 JSON 꺼내기·형식 맞추기만 확인(네트워크·비용 없음)."""
    from core import llm

    class R:
        def raise_for_status(self): pass
        def json(self):
            return {"choices": [{"message": {"content": '답: {"commands": [], "search": {"query": "닥터 하늘", "then": "play", "use_history": true, "pick_history": "닥터 하늘 2회"}}'}}]}

    monkeypatch.setenv("LLM_PROVIDER", "api")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "fake")
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: R())
    it = llm.classify("그 뭐냐 저번에 보던 거", ["닥터 하늘 2회", "바다의 소리"])
    assert it.engine == "llm" and it.search.query == "닥터 하늘 2회" and it.search.then == "play"


@pytest.mark.parametrize("rule, text", [(r, e) for r in COMMAND_RULES for e in r["examples"]])
def test_examples_in_json(rule, text):
    """command_rules.json의 예문이 위에 있는 다른 규칙에 먼저 걸리지 않고 제 규칙으로 처리된다."""
    assert next(r for r in COMMAND_RULES if r["re"].search(_verb_base(text))) is rule
    [(name, args)] = cmds(text)
    assert name == rule["command"] and ("do" in rule or args == rule.get("args", {}))
