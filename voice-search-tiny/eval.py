"""정확도와 속도 재기. 질문은 voice-search-lite의 시험지 283개, 오타는 여기서 만든다.

  python eval.py [영상 목록.json] [앞에서부터 몇 개]

1번 결과가 정답이면 맞음, 답이 없는 질문은 빈 결과면 맞음으로 센다.
"""

import json
import random
import re
import sys
import time
from pathlib import Path

import numpy as np

from engine import Engine

DATA = Path(__file__).parent.parent / "voice-search-lite/data"
# 두벌식 자판에서 바로 옆 글쇠를 누른 오타를 만든다
KEYS = ["ㅂㅈㄷㄱㅅㅛㅕㅑㅐㅔ", "ㅁㄴㅇㄹㅎㅗㅓㅏㅣ", "ㅋㅌㅊㅍㅠㅜㅡ"]
PLACE = {c: (x + y * 0.5, y) for y, row in enumerate(KEYS) for x, c in enumerate(row)}
FIRST, MIDDLE = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ", "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
LAST = " ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"


def typo(text: str, r: random.Random) -> str:
    def beside(c, letters):
        if c not in PLACE:
            return c
        x, y = PLACE[c]
        near = [d for d in PLACE if d != c and d in letters and abs(PLACE[d][0] - x) <= 1.1 and abs(PLACE[d][1] - y) <= 1]
        return r.choice(near) if near else c

    places = [i for i, c in enumerate(text) if "가" <= c <= "힣"]
    for _ in range(9):  # 옆 글쇠가 없어 그대로면 다시 고른다
        i, dice = r.choice(places), r.random()
        code = ord(text[i]) - 0xAC00
        a, b, c = code // 588, code % 588 // 28, code % 28
        if dice < 0.4:
            a = FIRST.index(beside(FIRST[a], FIRST))
        elif dice < 0.8:
            b = MIDDLE.index(beside(MIDDLE[b], MIDDLE))
        else:
            c = 0 if r.random() < 0.5 else LAST.index(beside(LAST[c], LAST))
        new = text[:i] + chr(0xAC00 + a * 588 + b * 28 + c) + text[i + 1 :]
        if new != text:
            return new
    return text


def typo_questions(videos: list[dict], seed: int, each: int) -> list[dict]:
    """제목에서 이어진 낱말 1~3개를 뽑아 오타를 1개, 2개 낸다. 정답은 그 낱말이 모두 제목에 있는 영상."""
    r, out = random.Random(seed), []
    for v in videos:
        words = re.findall("[가-힣]{2,}", v["title"])
        if v.get("episode") or not words:
            continue
        for _ in range(each):
            n = min(len(words), r.randint(1, 3))
            start = r.randrange(len(words) - n + 1)
            text = " ".join(words[start : start + n])
            if len(text) < 3:
                continue
            answers = {x["video_id"] for x in videos if all(w in x["title"].replace(" ", "") for w in text.split())}
            if len(answers) > 8:
                continue
            for count in (1, 2):
                wrong = text
                for _ in range(count):
                    wrong = typo(wrong, r)
                out.append({"q": wrong, "answers": answers, "kind": f"오타 {count}개"})
    return out


def score(engine: Engine, questions: list[dict]) -> dict[str, list[bool]]:
    out: dict[str, list[bool]] = {}
    for q in questions:
        found = engine.search(q["q"])["results"]
        right = found[0]["video_id"] in q["answers"] if found and q["answers"] else not found and not q["answers"]
        out.setdefault(q["kind"], []).append(right)
    return out


def exam() -> list[dict]:
    asked = [q for name in ("sample", "more") for q in json.loads((DATA / f"eval_questions.{name}.json").read_text(encoding="utf-8"))["questions"]]
    return [{**q, "answers": {q["expect"], *q.get("alt", [])} if q["expect"] else set()} for q in asked]


if __name__ == "__main__":
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else DATA / "videos.sample.json"
    videos = json.loads(source.read_text(encoding="utf-8"))["videos"][: int(sys.argv[2]) if len(sys.argv) > 2 else None]
    start = time.perf_counter()
    engine = Engine(videos)
    print(f"영상 {len(videos):,}개, 준비 {time.perf_counter() - start:.1f}초")
    questions, typos = exam(), typo_questions(videos[:60], 11, 3)
    for name, asked in (("시험지", questions), ("오타", typos)):
        result = score(engine, asked)
        print(f"{name}: {sum(map(sum, result.values()))}/{sum(map(len, result.values()))} ·", ", ".join(f"{k} {sum(v)}/{len(v)}" for k, v in result.items()))
    took = []
    for q in (questions + typos) * 2:
        start = time.perf_counter()
        engine.search(q["q"])
        took.append((time.perf_counter() - start) * 1000)
    print("검색 1번: 절반은 {:.1f}ms 안, 100번 중 95번은 {:.1f}ms 안".format(*np.percentile(took, [50, 95])))
