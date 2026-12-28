"""python test_engine.py  (모델 파일이 있어야 한다)"""

import json
import random
from pathlib import Path

from engine import Engine, edits, jamo

VIDEOS = json.loads((Path(__file__).parent.parent / "voice-search-lite/data/videos.sample.json").read_text(encoding="utf-8"))["videos"]
engine = Engine(VIDEOS)


def first(text):
    found = engine.search(text)
    return found["by"], found["results"][0]["title"] if found["results"] else None


def slow_edits(a, b):
    row = list(range(len(b) + 1))
    for i, c in enumerate(a, 1):
        new = [i]
        for j, d in enumerate(b, 1):
            new.append(min(row[j] + 1, new[-1] + 1, row[j - 1] + (c != d)))
        row = new
    return row[-1]


r = random.Random(1)
for _ in range(2000):
    a, b = ("".join(r.choice("abcd") for _ in range(r.randint(low, 12))) for low in (1, 0))
    places = {}
    for i, c in enumerate(a):
        places[c] = places.get(c, 0) | 1 << i
    assert edits(places, len(a), b) == slow_edits(a, b), (a, b)
assert jamo("각") == "\u1100\u1161\u11a8"

assert first("짐장 김치 담구는 법")[1] == first("김장 김치 담그는 법")[1] != None
assert first("저태계 비밀 이십일 회") == first("저택의 비밀 21회")
assert first("저택의 비밀 21회")[0] == "회차"
assert engine.search("저택의 비밀 999회")["results"] == []  # 없는 회차에 다른 회차를 내놓지 않는다
assert first("바다 보면서 커피 마시는 곳") == ("글자+뜻", "강릉 안목해변 커피거리 투어")
for empty in ("", "   ", "?!", "ㅋㅋㅋ"):
    assert engine.search(empty)["results"] == [], empty
assert len(engine.search("영상 " * 5000)["results"]) <= 5  # 아주 긴 말도 받는다
assert Engine([]).search("김치")["results"] == []  # 영상이 하나도 없어도 켜진다
print("모두 통과")
