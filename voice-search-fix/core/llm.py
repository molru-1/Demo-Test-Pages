"""규칙으로 판단이 안 될 때만 쓰는 LLM 판단(기본 꺼짐).

  LLM_PROVIDER=api   OpenAI 호환 POST {LLM_BASE_URL}/chat/completions (LLM_API_KEY, LLM_MODEL)
  LLM_PROVIDER=off   (기본) 부르지 않고 needs_llm=True만 돌려준다
외부 API는 비용이 드니 팀 일정 전에는 켜지 않는다. 키는 환경 변수에서만 읽는다.
"""
from __future__ import annotations

import json
import os
import re

import httpx

from .intent import Command, Intent, SearchIntent, _say, tidy

COMMANDS = "play, pause, seek{seconds}, volume{step}, mute{on}, description{on}, subtitle{on}, fullscreen{on}, speed{rate|step}, select{index,play}, next, prev, read_results, help"

PROMPT = f"""너는 시각장애인용 동영상 플랫폼의 음성 명령 해석기다. 사용자가 한 말(음성 인식 결과라 오타가 있을 수 있음)을 보고 JSON 하나만 답한다.
형식: {{"commands": [{{"name": "...", "args": {{...}}}}], "search": null 또는 {{"query": "검색어", "then": "play|list", "use_history": true|false, "pick_history": "시청 기록 중 고른 제목 또는 null"}}}}
쓸 수 있는 명령: {COMMANDS}. 명령은 말한 순서대로. 영상을 찾는 말이면 search에 핵심 검색어만 넣는다.
'저번에 보던 거'처럼 시청 기록을 가리키면 use_history=true, 아래 시청 기록에서 맞는 것이 있으면 pick_history에 그 제목을 넣는다."""


def enabled() -> bool:
    return (os.getenv("LLM_PROVIDER") or "off").strip() == "api"


def classify(text: str, history: list[str] | None = None) -> Intent:
    base = (os.getenv("LLM_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
    key, model = os.getenv("LLM_API_KEY"), os.getenv("LLM_MODEL")
    if not (key and model):
        raise RuntimeError("LLM_API_KEY와 LLM_MODEL을 정해 주세요")
    user = f"[시청 기록]\n" + "\n".join(f"- {h}" for h in (history or [])[:20]) + f"\n[사용자 말]\n{text}"
    r = httpx.post(f"{base}/chat/completions", headers={"Authorization": f"Bearer {key}"}, timeout=20,
                   json={"model": model, "temperature": 0, "max_tokens": 300,
                         "messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": user}]})
    r.raise_for_status()
    raw = r.json()["choices"][0]["message"]["content"]
    m = re.search(r"\{.*\}", raw, re.S)  # 모델이 앞뒤에 말을 붙여도 JSON만 꺼낸다
    if not m:
        raise ValueError(f"LLM 답이 JSON이 아니에요: {raw[:80]}")
    d = json.loads(m.group(0))
    cmds = tidy([Command(c["name"], c.get("args") or {}) for c in d.get("commands") or [] if c.get("name")])
    s = d.get("search")
    search = None
    if s:
        q = (s.get("pick_history") or s.get("query") or "").strip()
        search = SearchIntent(q, bool(q), "search" if q else "history", s.get("then") or "list",
                              {"history": True} if s.get("use_history") else {})
    kind = "mixed" if cmds and search else "command" if cmds else "search" if search else "unknown"
    it = Intent(text, kind, cmds, search, False, f"LLM({model})이 판단했어요", engine="llm")
    it.say = _say(it)
    return it
