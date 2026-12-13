"""Choosing the LLM adapter from the environment, and the Gemini function-calling loop (against a fake client)."""

from datetime import date

import pytest
from google.genai import types

from src.agent.agent import CaregiverAgent
from src.agent.fog_log import simulate_log
from src.agent.llm import GeminiLLM, OfflineLLM, make_llm
from src.agent.tools import Toolbox


@pytest.mark.parametrize("env", [{}, {"GEMINI_API_KEY": ""}, {"GEMINI_API_KEY": "  ", "GEMINI_MODEL": "x"}])
def test_without_an_api_key_the_agent_runs_offline(env):
    assert isinstance(make_llm(env), OfflineLLM)


def test_with_an_api_key_the_agent_uses_gemini_with_the_configured_model():
    llm = make_llm({"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "gemini-test"})
    assert isinstance(llm, GeminiLLM) and llm.mode == "gemini" and llm.model == "gemini-test"


def _reply(*parts: types.Part) -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=list(parts)))])


class FakeModels:
    """Replays scripted replies and records each request."""

    def __init__(self, replies):
        self.replies, self.requests = list(replies), []

    def generate_content(self, *, model, contents, config):
        self.requests.append({"model": model, "contents": list(contents), "config": config})
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


class FakeClient:
    def __init__(self, replies):
        self.models = FakeModels(replies)


@pytest.fixture(scope="module")
def tools(tmp_path_factory):
    return Toolbox(simulate_log(date(2026, 12, 13)), out_dir=tmp_path_factory.mktemp("reports"))


def test_gemini_calls_the_tools_it_asks_for_and_words_the_answer_from_their_results(tools):
    client = FakeClient([
        _reply(types.Part(function_call=types.FunctionCall(name="event_stats", args={"period": "this_week"}))),
        _reply(types.Part(text="這週凍結 50 次，比上週多。")),
    ])
    answer = CaregiverAgent(tools, GeminiLLM(client, model="gemini-test")).ask("這週凍結了幾次？")
    this_week = tools.call("event_stats", {"period": "this_week"})["data"]["count"]

    assert answer.mode == "gemini"
    assert [(c.name, c.args) for c in answer.tool_calls] == [("event_stats", {"period": "this_week"})]
    assert answer.text.startswith("這週凍結 50 次，比上週多。")
    assert "出處" in answer.text and answer.sources[0] in answer.text  # sources attached by the agent

    first, second = client.models.requests
    declared = {f.name for t in first["config"].tools for f in t.function_declarations}
    assert declared == {"query_events", "event_stats", "distribution", "search_knowledge", "weekly_report"}
    returned = second["contents"][-1].parts[0].function_response
    assert returned.name == "event_stats" and returned.response["data"]["count"] == this_week


def test_a_tool_error_goes_back_to_gemini_instead_of_crashing(tools):
    client = FakeClient([
        _reply(types.Part(function_call=types.FunctionCall(name="event_stats", args={"period": "yesterday"}))),
        _reply(types.Part(text="抱歉，只能查這週、上週或最近四週。")),
    ])
    answer = CaregiverAgent(tools, GeminiLLM(client, model="gemini-test")).ask("昨天凍結幾次？")
    assert answer.text.startswith("抱歉")
    assert "error" in client.models.requests[1]["contents"][-1].parts[0].function_response.response


def test_when_gemini_fails_the_agent_answers_offline_and_says_so(tools):
    client = FakeClient([RuntimeError("network down")])
    answer = CaregiverAgent(tools, GeminiLLM(client, model="gemini-test")).ask("這週凍結了幾次？")
    assert answer.mode == "offline"
    assert [c.name for c in answer.tool_calls] == ["event_stats"]
    assert "離線模式" in answer.text


def test_an_error_in_our_own_code_is_not_hidden_as_a_gemini_failure(tools):
    class BrokenToolbox(Toolbox):
        def event_stats(self, period="this_week"):
            raise KeyError("bug")

    client = FakeClient([
        _reply(types.Part(function_call=types.FunctionCall(name="event_stats", args={"period": "this_week"}))),
    ])
    broken = BrokenToolbox(tools.log, out_dir=tools.out_dir)
    with pytest.raises(KeyError):
        CaregiverAgent(broken, GeminiLLM(client, model="gemini-test")).ask("這週凍結了幾次？")
