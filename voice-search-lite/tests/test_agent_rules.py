"""규칙(agent_rules.json)이 맡을 말과 LLM에 넘길 말. 네트워크와 비용이 없다."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import agent_rules  # noqa: E402
from agent import Agent  # noqa: E402
from agent_bench import CASES, HELD_OUT, READS, TOOLS, VirtualTools, judge  # noqa: E402
from agent_rules import RULES, quick, won  # noqa: E402


def talk(*says, playing="v1"):
    """LLM을 부르면 'LLM'이라고 답하는 대화. (도구, 마지막 답)"""
    tools = VirtualTools(playing)
    ag = Agent(tools, llm=lambda messages: {"content": "LLM"})
    return tools, [ag.say(s) for s in says][-1]


def did(tools):
    return [c for c in tools.calls if c[0] not in READS]


def test_json_is_valid():
    names = {t["function"]["name"] for t in TOOLS}
    for r in RULES:
        assert r["tool"] is None or r["tool"] in names, r
        assert "do" not in r or hasattr(agent_rules, "do_" + r["do"]), r


@pytest.mark.parametrize("rule, text", [(r, e) for r in RULES for e in r["examples"]])
def test_examples_in_json(rule, text):
    assert any(p.fullmatch(agent_rules._clean(text)) for p in rule["re"])
    assert talk(text, playing="v59")[1] != "LLM"


@pytest.mark.parametrize("case", CASES + HELD_OUT, ids=lambda c: " / ".join(c[1]))
def test_bench_sentences_are_right_or_left_to_llm(case):
    tools, answer = talk(*case[1], playing=case[2])
    assert answer == "LLM" or judge(case, tools, answer), (answer, tools.calls)


@pytest.mark.parametrize("text", [
    # 반대이거나 바꿔 말한 것
    "좋아요 누르지 마", "구독하지 마", "좋아요 누를까 말까", "저택의 비밀 21회 말고 22회 틀어줘", "김치 영상 말고 다른 거 틀어줘", "댓글 달지 마", "타이머 맞추지 마",
    # 쓸 말이 어디까지인지 모르는 것
    "좋아요 누르고 최고예요라고 댓글 달아 줘", "이 영상에 최고예요라고 댓글 달아 줘", "귀여운 고양이라고 댓글 달아 줘", "엄마가 최고라고 하라고 댓글 달아 줘", "댓글 달아 줘",
    # 값이나 대상이 모자란 것
    "후원해 줘", "조금만 후원해 줘", "천 원인지 만 원인지 후원해 줘", "확인 없이 만 원 후원해 줘", "0분 뒤에 꺼 줘", "이따가 꺼 줘", "볼륨 최대로 올려줘", "10배속으로 틀어줘",
    "느린 채널 구독해 줘", "음악 틀어줘", "영화 틀어줘", "그거 틀어줘", "두 번째 거 틀어줘", "다음 영상", "다음 화 틀어줘", "파도 틀어줄 수 있어?",
    # 뜻을 알아야 하는 것
    "잠 잘 때 듣기 좋은 거 틀어줘", "아침에 하는 요가 틀어줘", "저번에 보던 거 중에 요리하는 거 틀어줘", "대장금 21회 틀어줘", "떡뽁이 레시피 틀어 줘", "치킨 시켜 줘", "안녕", "소리가 왜 작아?",
    # 하나는 알지만 하나는 모르는 것: 반만 하면 안 된다
    "좋아요 누르고 치킨 시켜 줘", "볼륨 올리고 신나는 거 틀어줘", "자막 켜고 잠 잘 오는 거 찾아줘"])
def test_unclear_words_go_to_llm_and_change_nothing(text):
    tools, answer = talk(text)
    assert answer == "LLM" and did(tools) == []


@pytest.mark.parametrize("says, want", [
    (["일 점 오배속으로 틀어줘"], [("control_player", {"action": "speed", "value": 1.5})]),
    (["2배속", "더 느리게"], [("control_player", {"action": "speed", "value": 2.0}), ("control_player", {"action": "speed", "value": 1.75})]),
    (["일 분 삼십 초 뒤로"], [("control_player", {"action": "seek", "value": -90})]),
    (["멈춰", "틀어줘"], [("control_player", {"action": "pause"}), ("control_player", {"action": "play"})]),
    (["저택의 비밀 1회 찾아줘", "그거 틀어줘"], [("play_video", {"video_id": "v9"})]),
    (["나중에 볼 목록에 뭐 있어?", "두 번째 거 틀어줘"], [("play_video", {"video_id": "v42"})]),
    (["닥터 하늘 1회 틀어줘", "다음 화"], [("play_video", {"video_id": "v12"}), ("play_video", {"video_id": "v13"})]),
    (["닥터 하늘 2회 틀어줘", "다음 화"], [("play_video", {"video_id": "v13"})]),
    (["빗소리 틀고 구독해 줘"], [("play_video", {"video_id": "v26"}), ("subscribe", {"channel": "자연소리", "on": True})]),  # 새로 튼 영상의 채널
    (["말하는 속도 빠르게 해 줘", "더 빨리 말해 줘"], [("set_reading_speed", {"rate": 1.25}), ("set_reading_speed", {"rate": 1.5})]),
    (["한 시간 반 뒤에 꺼 줘"], [("set_sleep_timer", {"minutes": 90})]),
    # 후원: 규칙이 금액을 묻고, 바로 다음 말의 분명한 동의에만 한 번 보낸다
    (["만 원 후원해 줘", "응 보내 줘"], [("donate", {"amount_won": 10000})]),
    (["만 원 후원해 줘", "응", "응"], [("donate", {"amount_won": 10000})]),
    (["만 원 후원해 줘"], []), (["만 원 후원해 줘", "아니야 취소"], []), (["만 원 후원해 줘", "응 근데 잠깐"], []),
    (["만 원 후원해 줘", "오천 원으로 해 줘"], []), (["만 원 후원해 줘", "볼륨 올려 줘", "응"], []), (["만 원 후원해 줘", "..."], []),
])
def test_conversations(says, want):
    assert did(talk(*says)[0]) == want


def test_nothing_playing_is_answered_without_llm():
    for text in ("십 초 뒤로", "좋아요 눌러 줘", "댓글 읽어 줘", "만 원 후원해 줘"):
        tools, answer = talk(text, playing=None)
        assert "없어요" in answer and tools.calls == []


def test_answer_after_llm_question_goes_to_llm():
    tools = VirtualTools("v1")
    it = iter([{"content": "어떤 영상을 틀까요?"}, {"content": "LLM"}])
    ag = Agent(tools, llm=lambda messages: next(it))
    ag.say("신나는 거 틀어줘")
    assert ag.say("그만") == "LLM" and did(tools) == []


def test_won():
    assert [won(s) for s in ("천", "만", "이만 오천", "5,000", "3만 5천", "십만", "오백")] == [1000, 10000, 25000, 5000, 35000, 100000, 500]


def test_missing_tool_goes_to_llm():
    from agent import Tools
    tools = Tools("http://unused")  # 좋아요 도구가 없는 구성
    tools.playing = "v1"
    assert quick("좋아요 눌러 줘", tools) is None
