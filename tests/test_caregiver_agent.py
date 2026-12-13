"""The caregiver agent in offline mode (no API key): it picks the right tools, answers, cites, and disclaims."""

from datetime import date

import pytest

from src.agent.agent import DEMO_QUESTIONS, CaregiverAgent
from src.agent.fog_log import simulate_log
from src.agent.llm import ANOMALY_ADVICE_QUESTION, OfflineLLM
from src.agent.tools import Toolbox

# Demo question -> (tool calls the offline planner must make, whether the medical disclaimer is required).
EXPECTED = {
    "這週凍結了幾次？跟上週比呢？": ([("event_stats", {"period": "this_week"})], False),
    # The simulated week has an anomaly day, so the answer also brings the when-to-see-a-doctor card.
    "凍結大多在什麼時段、什麼情境發生？有沒有比較異常的日子？": (
        [("distribution", {"period": "this_week"}), ("search_knowledge", {"question": ANOMALY_ADVICE_QUESTION})], True),
    "列出最近 5 次轉身時發生的凍結紀錄": (
        [("query_events", {"period": "last_4_weeks", "context": "轉身", "limit": 5})], False),
    "鞋墊的震動提示真的有用嗎？": ([("search_knowledge", {"question": "鞋墊的震動提示真的有用嗎？"})], True),
    "幫我產生這週的週報": ([("weekly_report", {})], True),
}


@pytest.fixture(scope="module")
def agent(tmp_path_factory):
    tools = Toolbox(simulate_log(date(2026, 12, 13)), out_dir=tmp_path_factory.mktemp("reports"))
    return CaregiverAgent(tools, OfflineLLM())


def test_the_demo_questions_are_the_five_the_offline_planner_is_checked_on():
    assert list(DEMO_QUESTIONS) == list(EXPECTED)


@pytest.mark.parametrize("question", list(EXPECTED))
def test_offline_mode_picks_the_right_tool_and_answers_with_sources(agent, question):
    calls, medical = EXPECTED[question]
    answer = agent.ask(question)
    assert answer.mode == "offline"
    assert [(c.name, c.args) for c in answer.tool_calls] == calls
    for call in answer.tool_calls:
        assert call.result["summary"].splitlines()[0] in answer.text  # the tool's finding is in the answer
    assert answer.sources and "出處" in answer.text
    assert all(source in answer.text for source in answer.sources)
    assert answer.disclaimer is medical
    assert ("不能取代醫師" in answer.text) is medical


def test_a_question_with_two_intents_calls_both_tools_and_a_medical_one_is_disclaimed(agent):
    answer = agent.ask("上週凍結幾次？需要回診嗎？")
    assert [c.name for c in answer.tool_calls] == ["event_stats", "search_knowledge"]
    assert answer.tool_calls[0].args == {"period": "last_week"}
    assert answer.disclaimer and "不能取代醫師" in answer.text


def test_a_question_no_rule_recognises_falls_back_to_the_knowledge_cards(agent):
    answer = agent.ask("巴金森氏症是什麼？")
    assert [c.name for c in answer.tool_calls] == ["search_knowledge"]
