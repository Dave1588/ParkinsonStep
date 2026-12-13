"""The caregiver agent: an LLM adapter picks tools and words the answer; the agent itself attaches the sources
and, for medical questions, the disclaimer, so neither depends on what the model chooses to write."""

import re
from dataclasses import dataclass

from src.agent.llm import LLMUnavailable, OfflineLLM, ToolCall
from src.agent.tools import DISCLAIMER, Toolbox

# The demo script's questions (and suggestions for the ticket-07 dashboard); tests/test_caregiver_agent.py checks
# the offline planner on each.
DEMO_QUESTIONS = [
    "這週凍結了幾次？跟上週比呢？",
    "凍結大多在什麼時段、什麼情境發生？有沒有比較異常的日子？",
    "列出最近 5 次轉身時發生的凍結紀錄",
    "鞋墊的震動提示真的有用嗎？",
    "幫我產生這週的週報",
]
_MEDICAL_QUESTION = re.compile(r"藥|醫|回診|治療|復健|症狀|跌倒|病")


@dataclass
class Answer:
    text: str  # Markdown: the answer, its sources and (if medical) the disclaimer
    tool_calls: list[ToolCall]
    sources: list[str]
    disclaimer: bool
    mode: str  # "offline" or "gemini"


def _is_medical(question: str, calls: list[ToolCall]) -> bool:
    """Medical if the question is, if a cited knowledge card is, or if it is the weekly report (which advises)."""
    return bool(_MEDICAL_QUESTION.search(question)) or any(
        c.name == "weekly_report" or any(card["medical"] for card in c.result["data"].get("cards", []))
        for c in calls)


class CaregiverAgent:
    def __init__(self, toolbox: Toolbox, llm=None):
        self.toolbox = toolbox
        self.llm = llm or OfflineLLM()

    def ask(self, question: str) -> Answer:
        llm = self.llm
        try:
            text, calls = llm.run(question, self.toolbox)
        except LLMUnavailable as error:
            llm = OfflineLLM()
            text, calls = llm.run(question, self.toolbox)
            text = f"（{self.llm.mode} 無法回應（{error}），改用離線模式回答。）\n\n{text}"
        sources = list(dict.fromkeys(s for c in calls for s in c.result["sources"]))
        medical = _is_medical(question, calls)
        parts = [text.strip()]
        if sources:
            parts.append("**出處**\n" + "\n".join(f"- {s}" for s in sources))
        if medical:
            parts.append(f"> ⚠️ {DISCLAIMER}")
        return Answer("\n\n".join(parts), calls, sources, medical, llm.mode)
