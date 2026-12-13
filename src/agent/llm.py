"""LLM adapters: the part of the caregiver agent that understands the question and picks tools.

Both adapters share one interface, `run(question, toolbox) -> (text, calls)`, so the provider can be swapped:
- OfflineLLM: keyword rules pick the tools; the answer is the tools' own summaries. Needs no key or network.
- GeminiLLM: Gemini function calling (google-genai SDK), used when GEMINI_API_KEY is set (see `make_llm`).
"""

import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field

from src.agent.fog_log import CONTEXTS
from src.agent.tools import TOOL_SPECS, Toolbox

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"  # used when GEMINI_MODEL is empty
MAX_STEPS = 5  # Gemini rounds per question; each round may call several tools


@dataclass
class ToolCall:
    name: str
    args: dict
    result: dict = field(repr=False)


# Intents in answer order: (tool, pattern). A weekly-report request is answered by the report alone.
_INTENTS = [
    ("query_events", r"列出|明細|哪幾次|最近\s*\d*\s*次|紀錄"),
    ("distribution", r"時段|幾點|情境|場合|在哪|哪裡|分布|異常|不尋常|特別多"),
    ("event_stats", r"幾次|多少次|次數|統計|趨勢|變多|變少|增加|減少|平均|多久|比上週|跟上週"),
    ("search_knowledge", r"為什麼|怎麼辦|怎麼做|建議|有用|有效|應該|回診|醫生|醫師|藥|提示|節拍器|運動|復健|防跌|跌倒"
                         r"|是什麼|準不準|誤報"),
]
_REPORT = r"週報|報告|報表"
# Words for each situation in the log.
_CONTEXT_WORDS = {"轉身": r"轉身|轉彎|迴轉", "通過門口": r"門口|進門|出門", "起步": r"起步|開始走|起身",
                  "狹窄空間": r"狹窄|走道|窄", "雙重任務": r"雙重任務|邊走邊|一邊", "直線行走": r"直線"}
assert _CONTEXT_WORDS.keys() == CONTEXTS.keys(), "keep _CONTEXT_WORDS in step with fog_log.CONTEXTS"
# Asked of the knowledge cards when the numbers show an anomaly day, so the answer also says what to do about it.
ANOMALY_ADVICE_QUESTION = "凍結變多了，什麼時候應該回診看醫生？"


class LLMUnavailable(Exception):
    """The LLM provider could not answer (network, quota, key); the agent then answers offline."""


def _period(question: str, default: str) -> str:
    if re.search(r"這週|本週|這星期|這禮拜", question):
        return "this_week"
    if re.search(r"(?<![比跟和])上週|上星期|上禮拜", question):
        return "last_week"
    if re.search(r"四週|一個月|這個月|這幾週", question):
        return "last_4_weeks"
    return default


def plan_offline(question: str) -> list[tuple[str, dict]]:
    """The tool calls keyword rules choose for a question; the knowledge cards when nothing else matches."""
    if re.search(_REPORT, question):
        return [("weekly_report", {})]
    calls = []
    for tool, pattern in _INTENTS:
        if not re.search(pattern, question):
            continue
        if tool == "search_knowledge":
            calls.append((tool, {"question": question}))
        elif tool == "query_events":
            args = {"period": _period(question, "last_4_weeks")}
            context = next((c for c, words in _CONTEXT_WORDS.items() if re.search(words, question)), None)
            if context:
                args["context"] = context
            limit = re.search(r"(\d+)\s*次", question)
            if limit:
                args["limit"] = int(limit.group(1))
            calls.append((tool, args))
        else:
            calls.append((tool, {"period": _period(question, "this_week")}))
    return calls or [("search_knowledge", {"question": question})]


class OfflineLLM:
    mode = "offline"

    def run(self, question: str, toolbox: Toolbox) -> tuple[str, list[ToolCall]]:
        calls = [ToolCall(name, args, toolbox.call(name, args)) for name, args in plan_offline(question)]
        anomalous = any(c.result["data"].get("anomaly_days") for c in calls)
        if anomalous and not any(c.name == "search_knowledge" for c in calls):
            args = {"question": ANOMALY_ADVICE_QUESTION}
            calls.append(ToolCall("search_knowledge", args, toolbox.call("search_knowledge", args)))
        return "\n\n".join(c.result["summary"] for c in calls), calls


SYSTEM_PROMPT = """你是 ParkinsonStep 的照護助理，對象是巴金森氏症患者的照護者與物理治療師。
- 數字一律來自工具結果，不要自己估算或編造；需要時可以連續呼叫多個工具。
- 醫學或照護知識只根據 search_knowledge 回傳的知識卡回答，並提到卡片標題；知識卡沒有寫的就說不知道。
- 事件紀錄是模擬資料，回答時不要說成真實病人的紀錄。
- 用繁體中文，簡潔、具體。出處與免責聲明由系統自動附上，不用另外列出。"""


class GeminiLLM:
    """Gemini function calling: the model picks tools (manual loop, so every call is recorded) and words the answer."""

    mode = "gemini"

    def __init__(self, client, model: str = DEFAULT_GEMINI_MODEL):
        self.client = client
        self.model = model

    def run(self, question: str, toolbox: Toolbox) -> tuple[str, list[ToolCall]]:
        from google.genai import types

        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=[types.Tool(function_declarations=[
                types.FunctionDeclaration(name=s["name"], description=s["description"],
                                          parameters_json_schema=s["parameters"]) for s in TOOL_SPECS])],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            temperature=0.2)
        contents = [types.Content(role="user", parts=[types.Part(text=question)])]
        calls: list[ToolCall] = []
        for _ in range(MAX_STEPS):
            try:
                response = self.client.models.generate_content(model=self.model, contents=contents, config=config)
            except Exception as error:  # noqa: BLE001 - whatever the SDK or transport raises
                raise LLMUnavailable(f"{type(error).__name__}: {error}") from error
            if not response.function_calls:
                return response.text or "", calls
            contents.append(response.candidates[0].content)
            parts = []
            for requested in response.function_calls:
                args = dict(requested.args or {})
                try:
                    result = toolbox.call(requested.name, args)
                    calls.append(ToolCall(requested.name, args, result))
                except (TypeError, ValueError) as error:  # bad name or arguments: let the model correct itself
                    result = {"error": str(error)}
                parts.append(types.Part.from_function_response(name=requested.name, response=_jsonable(result)))
            contents.append(types.Content(role="user", parts=parts))
        # Out of rounds: answer with what the tools found.
        return "\n\n".join(c.result["summary"] for c in calls), calls


def _jsonable(result: dict) -> dict:
    return json.loads(json.dumps(result, ensure_ascii=False, default=str))


def make_llm(env: Mapping[str, str] | None = None):
    """GeminiLLM when GEMINI_API_KEY is set (model from GEMINI_MODEL), otherwise OfflineLLM."""
    env = os.environ if env is None else env
    key = env.get("GEMINI_API_KEY", "").strip()
    if not key:
        return OfflineLLM()
    from google import genai

    return GeminiLLM(genai.Client(api_key=key), model=env.get("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL)
