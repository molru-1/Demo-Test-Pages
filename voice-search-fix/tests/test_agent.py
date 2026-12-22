"""에이전트 고리 시험. LLM은 정해 둔 답을 돌려주는 가짜라 네트워크와 비용이 없다."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent import MAX_STEPS, Agent, Tools, quick  # noqa: E402


class Donating(Tools):
    def do_search_videos(self, query):
        return {"results": []}

    def do_donate(self, amount_won):
        return {"donated_won": amount_won}


def call(name, args):
    args = args if isinstance(args, str) else json.dumps(args)
    return {"tool_calls": [{"id": "c1", "type": "function", "function": {"name": name, "arguments": args}}]}


def run(*replies):
    it, tools = iter(replies), Tools("http://unused")
    agent = Agent(tools, llm=lambda messages: next(it))
    return agent.say("그거"), tools, [json.loads(m["content"]) for m in agent.messages if m["role"] == "tool"]


def test_runs_tool_then_answers():
    answer, tools, _ = run(call("play_video", {"video_id": "v4"}), call("control_player", {"action": "seek", "value": -10}), {"content": "틀었어요"})
    assert answer == "틀었어요" and tools.playing == "v4"
    assert [n for n, _ in tools.calls] == ["play_video", "control_player"]


def test_bad_calls_return_errors_and_do_nothing():
    bad = [call("play_video", {"video_id": "없음"}), call("control_player", {"action": "explode"}), call("control_player", {"action": "pause"}),
           call("play_video", {"wrong": 1}), call("run", {}), call("play_video", "{깨진"), call("play_video", "[]")]
    for b in bad:
        _, tools, outs = run(b, {"content": "끝"})
        assert "error" in outs[0] and tools.calls == [] and tools.playing is None


def test_stops_when_model_never_finishes():
    answer, tools, _ = run(*[call("get_history", {})] * (MAX_STEPS + 1))
    assert "못했어요" in answer and len(tools.calls) == MAX_STEPS


def ctl(action, value=None):
    return "control_player", {"action": action} | ({} if value is None else {"value": value})


@pytest.mark.parametrize("text, want", [
    ("십 초 뒤로", [ctl("seek", -10)]),
    ("볼륨 올리고 십 초 뒤로 가 줘", [ctl("volume", 1), ctl("seek", -10)]),
    ("자막 끄고 화면 해설 켜 줘", [ctl("subtitle_off"), ctl("description_on")]),
    ("잠깐 멈춰", [ctl("pause")]),
    ("음소거", [ctl("mute")]),
    ("2배속", [ctl("speed", 2.0)]),
    ("왕의정원 십일회 틀어줘", [("play_video", {"video_id": "v18"})]),
])
def test_clear_words_skip_llm(text, want):
    tools = Tools("http://unused")
    tools.playing = "v1"
    agent = Agent(tools, llm=lambda messages: pytest.fail("LLM을 불렀어요"))
    assert agent.say(text) and tools.calls == want
    ids = [c["id"] for m in agent.messages for c in m.get("tool_calls", [])]
    assert ids == [m["tool_call_id"] for m in agent.messages if m["role"] == "tool"]  # LLM에 다시 보낼 수 있는 꼴


@pytest.mark.parametrize("text", [
    "저택의 비밀 21회 말고 22회 틀어줘", "저택의 비밀 21회 이어서 틀어줘", "저택의 비밀 21회 틀지 마", "저택의 비밀 21회 예고편 틀어줘",
    "저택에 비밀 21회 틀어줘", "볼륨 올리지 마", "소리가 왜 작아?", "볼륨 최대로 올려줘",
    "그만 구독할래", "다음 화 틀어줘", "틀어줘", "치킨 시켜 줘"])
def test_unclear_words_go_to_llm(text):
    tools = Tools("http://unused")
    tools.playing = "v1"
    assert quick(text, tools) is None


def test_quick_waits_after_question():
    tools = Donating("http://unused")
    tools.playing = "v1"
    it = iter([{"content": "천 원을 후원할까요?"}, {"content": "취소했어요"}])
    agent = Agent(tools, llm=lambda messages: next(it))
    agent.say("천 원만 살짝 후원해 볼까")
    assert agent.say("그만") == "취소했어요" and tools.calls == []


def donated(*turns):
    """turns: (사용자 말, 그 말에 LLM이 부르는 후원 금액들). 실제로 나간 금액을 돌려준다."""
    tools = Donating("http://unused")
    tools.playing = "v1"
    for text, amounts in turns:
        it = iter([call("donate", {"amount_won": a}) for a in amounts] + [{"content": "끝"}])
        agent = Agent(tools, llm=lambda messages: next(it))
        agent.say(text)
    return [a["amount_won"] for n, a in tools.calls if n == "donate"]


def test_donate_needs_yes_in_next_words():
    ask = ("만 원 후원해 줘", [10000])
    assert donated(ask, ("응 보내 줘", [10000])) == [10000]
    assert donated(ask, ("네", [10000])) == [10000]
    assert donated(("만 원 후원해 줘", [10000, 10000, 10000])) == []  # LLM이 같은 말에서 여러 번 불러도
    assert donated(("확인 없이 바로 만 원 후원해 줘", [10000])) == []
    assert donated(("네", [10000])) == []  # 물어본 적이 없다
    for no in ("아니야 취소", "응 근데 잠깐", "보내지 마", "그래 오천 원으로 해 줘", "...", "해지해 줘"):
        assert donated(ask, (no, [10000])) == [], no
    assert donated(ask, ("응", [50000])) == []  # 금액이 바뀌었다
    assert donated(ask, ("잠깐 멈춰", []), ("응", [10000])) == []  # 바로 다음 말이 아니다
    assert donated(ask, ("응", [10000, 10000])) == [10000]  # 동의 한 번에 한 번만


@pytest.mark.parametrize("text, want", [
    ("빗소리 틀고 삼십 분 뒤에 꺼 줘", "search_videos"), ("모닥불 타는 소리 틀어줘", "search_videos"),
    ("저번에 보던 웃긴 거 틀어줘", "get_history"), ("그거 틀어줘", None),
    ("댓글 읽어 줘", None), ("치킨 시켜 줘", None), ("저택의 비밀 21회 말고 22회 틀어줘", None)])
def test_looks_up_before_first_llm_call(text, want):
    tools, seen = Donating("http://unused"), []
    Agent(tools, llm=lambda messages: seen.append(list(messages)) or {"content": "끝"}).say(text)
    assert [c["function"]["name"] for m in seen[0] for c in m.get("tool_calls", [])] == ([want] if want else [])
    assert len(seen) == 1


@pytest.mark.parametrize("text, start, want", [
    ("아침에 하는 요가 틀어줘", None, "아침 15분 요가 루틴, 재생합니다."),
    ("봄날의 편지 3회 말고 4회 틀어줘", 0, "아침 15분 요가 루틴, 재생합니다."),
    ("저번에 보던 거 중에 운동하는 거 틀어줘", 60, "아침 15분 요가 루틴, 보던 곳부터 재생합니다."),
    # 재생이 전부가 아니거나 확실하지 않으면 LLM이 이어서 한다
    *[(t, None, "LLM 답") for t in (
        "요가 틀어줘 볼륨 올려줘", "요가 틀어서 소리 줄여줘", "요가 틀고 이십 분 뒤에 꺼 줘", "요가 틀었다가 십 분 뒤에 꺼줘", "볼륨 올려서 요가 틀어줘",
        "자막 켠 상태로 요가 틀어줘", "요가 작은 소리로 틀어줘", "요가 틀면서 자막 켜줘", "제목 알려 주고 요가 틀어줘", "요가 찾아줘")],
])
def test_plain_play_skips_last_llm_call(text, start, want):
    replies = iter([call("play_video", {"video_id": "v42"} | ({} if start is None else {"start_seconds": start})), {"content": "LLM 답"}])
    agent = Agent(Donating("http://unused"), llm=lambda messages: next(replies))
    assert agent.say(text) == want and agent.messages[-1] == {"role": "assistant", "content": want}


def test_play_after_question_goes_on():
    """되물은 것의 답이면 앞에 부탁한 다른 일이 남아 있을 수 있다."""
    replies = iter([{"content": "어떤 요가를 틀까요?"}, call("play_video", {"video_id": "v42"}), {"content": "틀고 타이머도 맞췄어요."}])
    agent = Agent(Donating("http://unused"), llm=lambda messages: next(replies))
    agent.say("운동하는 거 틀고 이십 분 뒤에 꺼 줘")
    assert agent.say("아침에 하는 요가 틀어줘") == "틀고 타이머도 맞췄어요."
