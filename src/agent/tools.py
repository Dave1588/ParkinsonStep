"""The caregiver agent's tools. The analytics engine computes the numbers; the LLM only picks tools and explains.

Every tool returns a JSON-serialisable dict: `summary` (Chinese sentence(s) the offline planner shows as-is),
`data` (the numbers, what Gemini reads) and `sources` (what the answer cites).
"""

from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from sklearn.ensemble import IsolationForest

from src.agent.fog_log import CONTEXTS, SEED
from src.knowledge import KnowledgeBase

PERIODS = {"this_week": "這週", "last_week": "上週", "last_4_weeks": "最近四週"}
_PREVIOUS = {"this_week": "上週", "last_week": "上上週", "last_4_weeks": "再之前四週"}
LOG_SOURCE = "照護紀錄 `data/events.db` 的 `fog_log` 表（模擬資料，見 `python -m src.agent.simulate`）"
ANOMALY_SOURCE = "異常日：scikit-learn Isolation Forest（Liu, Ting & Zhou, 2008, https://doi.org/10.1109/ICDM.2008.17）"
DISCLAIMER = ("本報告與回答僅供照護參考，不能取代醫師或物理治療師的專業判斷；"
              "用藥、復健或症狀變化請諮詢醫療團隊。")
WEEK_DAYS = 7
HISTORY_DAYS = 28  # last_4_weeks, and the days anomaly days are judged against
MIN_HISTORY_DAYS = 14  # days with freezes in the last HISTORY_DAYS needed before any day is called anomalous
# Isolation Forest anomaly score s in (0, 1] (Liu et al., 2008): near 1 is clearly anomalous, about 0.5 everywhere
# means no distinct anomaly. sklearn's "auto" cut (0.5) flags ordinary days in a 28-day sample, so a day needs 0.7.
ANOMALY_SCORE = 0.7


class Toolbox:
    """The tools, bound to one freezing log. "Today" is the log's last day, so a stored log keeps answering."""

    def __init__(self, log: pd.DataFrame, *, out_dir: Path, today: date | None = None,
                 knowledge: KnowledgeBase | None = None):
        self.log = log.sort_values("occurred_at", kind="stable").reset_index(drop=True)
        self._knowledge = knowledge
        self.out_dir = Path(out_dir)
        self.today = today or (self.log["occurred_at"].max().date() if len(self.log) else date.today())

    def call(self, name: str, args: dict) -> dict:
        """Run the tool `name`; ValueError for a name that is not a tool, TypeError for arguments it does not take."""
        if name not in TOOL_NAMES:
            raise ValueError(f"no tool named {name!r}; tools are {sorted(TOOL_NAMES)}")
        return getattr(self, name)(**args)

    # ---- periods ---------------------------------------------------------------------------------------------
    def period_range(self, period: str) -> tuple[date, date]:
        """First and last day (inclusive) of a period; periods end on `today`, or a week before for last_week."""
        if period not in PERIODS:
            raise ValueError(f"unknown period {period!r}; use one of {sorted(PERIODS)}")
        days = HISTORY_DAYS if period == "last_4_weeks" else WEEK_DAYS
        end = self.today - timedelta(days=WEEK_DAYS) if period == "last_week" else self.today
        return end - timedelta(days=days - 1), end

    def _between(self, start: date, end: date) -> pd.DataFrame:
        day = self.log["occurred_at"].dt.date
        return self.log[(day >= start) & (day <= end)]

    @property
    def knowledge(self) -> KnowledgeBase:
        if self._knowledge is None:
            self._knowledge = KnowledgeBase.from_directory()
        return self._knowledge

    # ---- tools -----------------------------------------------------------------------------------------------
    def event_stats(self, period: str = "this_week") -> dict:
        start, end = self.period_range(period)
        events = self._between(start, end)
        length = (end - start).days + 1
        previous = self._between(start - timedelta(days=length), start - timedelta(days=1))
        count = len(events)
        data = {
            "period": period, "start": start.isoformat(), "end": end.isoformat(),
            "count": count, "previous_count": len(previous),
            "mean_duration_s": float(events["duration_s"].mean()) if count else None,
            "cued_fraction": float(events["cued"].mean()) if count else None,
        }
        summary = (f"{PERIODS[period]}（{start:%m/%d}–{end:%m/%d}）共凍結 {count} 次，"
                   f"{_PREVIOUS[period]} {len(previous)} 次")
        if count:
            summary += f"；平均持續 {data['mean_duration_s']:.1f} 秒，{data['cued_fraction']:.0%} 有觸發提示"
        if count:
            from src.agent.report import daily_chart  # matplotlib loads only when a chart is drawn
            data["chart"] = daily_chart(self, f"daily_{self.today.isoformat()}.png")
            summary += f"（每日次數圖：`{self.out_dir / data['chart']}`）"
        return {"summary": summary + "。", "data": data, "sources": [LOG_SOURCE]}

    def query_events(self, period: str = "this_week", context: str | None = None, limit: int = 10) -> dict:
        start, end = self.period_range(period)
        events = self._between(start, end)
        if context:
            events = events[events["context"] == context]
        recent = events.iloc[::-1].head(int(limit))
        rows = [{"occurred_at": f"{e.occurred_at:%Y-%m-%d %H:%M}", "context": e.context,
                 "duration_s": float(e.duration_s), "cued": bool(e.cued)} for e in recent.itertuples()]
        where = f"「{context}」時" if context else ""
        summary = f"{PERIODS[period]}{where}共 {len(events)} 次凍結"
        if rows:
            summary += f"，最近 {len(rows)} 次：\n" + "\n".join(
                f"- {r['occurred_at']}　{r['context']}　{r['duration_s']:.0f} 秒　{'有提示' if r['cued'] else '未提示'}"
                for r in rows)
        else:
            summary += "。"
        return {"summary": summary, "data": {"period": period, "context": context, "total": len(events),
                                              "events": rows}, "sources": [LOG_SOURCE]}

    def search_knowledge(self, question: str, k: int = 3) -> dict:
        hits = self.knowledge.search(question, k=k)
        cards = [{"id": h.card.id, "title": h.card.title, "medical": h.card.medical, "score": round(h.score, 3),
                  "file": f"knowledge/{h.card.path.name}", "body": h.card.body} for h in hits]
        if not cards:
            return {"summary": "知識庫找不到相關的知識卡。", "data": {"cards": []}, "sources": []}
        top, others = cards[0], cards[1:]
        summary = f"**{top['title']}**（`{top['file']}`）\n\n{top['body']}"
        if others:
            summary += "\n\n其他相關知識卡：" + "、".join(f"{c['title']}（`{c['file']}`）" for c in others)
        sources = list(dict.fromkeys(s for h in hits for s in h.card.sources))
        return {"summary": summary, "data": {"cards": cards}, "sources": sources}

    def distribution(self, period: str = "this_week") -> dict:
        start, end = self.period_range(period)
        events = self._between(start, end)
        by_time = _counts(events["occurred_at"].dt.hour.map(time_of_day))
        by_context = _counts(events["context"])
        anomalies = [d for d in self.anomaly_days() if start <= d <= end]
        data = {"period": period, "start": start.isoformat(), "end": end.isoformat(),
                "by_time_of_day": by_time, "by_context": by_context,
                "anomaly_days": [d.isoformat() for d in anomalies]}
        if not len(events):
            summary = f"{PERIODS[period]}沒有凍結紀錄。"
        else:
            summary = (f"{PERIODS[period]}凍結最常發生在{_top(by_time)}，"
                       f"情境以{_top(by_context)}最多。")
        if anomalies:
            summary += ("與最近四週相比，" + "、".join(f"{d:%m/%d}" for d in anomalies)
                        + " 的凍結次數或持續時間明顯偏多（Isolation Forest），值得留意當天的狀況。")
        sources = [LOG_SOURCE] + ([ANOMALY_SOURCE] if anomalies else [])
        return {"summary": summary, "data": data, "sources": sources}

    def weekly_report(self) -> dict:
        """Write this week's report (Markdown, charts, PDF) to out_dir."""
        from src.agent.report import write_weekly_report  # matplotlib loads only when a report is asked for
        return write_weekly_report(self)

    def daily(self, days: int = HISTORY_DAYS) -> pd.DataFrame:
        """Per-day count and mean duration over the `days` days ending today; days without freezes count 0."""
        start = self.today - timedelta(days=days - 1)
        events = self._between(start, self.today)
        per_day = events.groupby(events["occurred_at"].dt.date)["duration_s"].agg(["count", "mean"])
        index = pd.Index([start + timedelta(days=i) for i in range(days)], name="day")
        return per_day.reindex(index).fillna(0.0).rename(columns={"mean": "mean_duration_s"})

    def anomaly_days(self) -> list[date]:
        """Days of the last four weeks with an anomaly score >= ANOMALY_SCORE that are worse than a typical day.

        Isolation Forest also isolates unusually good days; a caregiver only needs the bad ones, so a flagged day
        must exceed the median in count or mean duration. With freezes on fewer than MIN_HISTORY_DAYS of those
        days there is no baseline, so no day is flagged.
        """
        daily = self.daily()
        if (daily["count"] > 0).sum() < MIN_HISTORY_DAYS:
            return []
        forest = IsolationForest(random_state=SEED).fit(daily)
        isolated = -forest.score_samples(daily) >= ANOMALY_SCORE
        worse = (daily > daily.median()).any(axis=1).to_numpy()
        return list(daily.index[isolated & worse])


# Upper bounds (exclusive, hour) of the parts of the day; hours from 21 to 5 are night.
_TIMES_OF_DAY = [(5, "夜間"), (8, "清晨"), (12, "上午"), (17, "下午"), (21, "傍晚"), (24, "夜間")]
TIMES_OF_DAY = list(dict.fromkeys(name for _, name in _TIMES_OF_DAY[1:]))  # in the order of a day


def time_of_day(hour: int) -> str:
    return next(name for bound, name in _TIMES_OF_DAY if hour < bound)


def _counts(values: pd.Series) -> dict[str, int]:
    """Counts, most frequent first (ties keep first appearance), as plain ints."""
    return {str(k): int(v) for k, v in values.value_counts(sort=True).items()}


def _top(counts: dict[str, int], n: int = 2) -> str:
    total = sum(counts.values())
    return "、".join(f"「{k}」{v} 次（{v / total:.0%}）" for k, v in list(counts.items())[:n])


_PERIOD_PARAM = {"type": "string", "enum": list(PERIODS),
                 "description": "this_week = 最近 7 天（到紀錄最後一天）；last_week = 再前 7 天；last_4_weeks = 最近 28 天"}

# Function declarations for LLM function calling (JSON Schema), one per Toolbox tool.
TOOL_SPECS = [
    {"name": "query_events",
     "description": "列出凍結事件明細（時間、情境、持續秒數、是否觸發提示），最新的在前。",
     "parameters": {"type": "object", "properties": {
         "period": _PERIOD_PARAM,
         "context": {"type": "string", "description": "只列這個情境：" + "、".join(CONTEXTS)},
         "limit": {"type": "integer", "description": "最多幾筆（預設 10）"}}}},
    {"name": "event_stats",
     "description": "凍結次數、與前一期比較、平均持續秒數、觸發提示的比例。",
     "parameters": {"type": "object", "properties": {"period": _PERIOD_PARAM}}},
    {"name": "distribution",
     "description": f"凍結的時段分布（{'、'.join(TIMES_OF_DAY)}）與情境分布，以及 Isolation Forest 找出的異常日。",
     "parameters": {"type": "object", "properties": {"period": _PERIOD_PARAM}}},
    {"name": "search_knowledge",
     "description": "在有出處的知識卡中檢索：凍結的成因與情境、提示（cueing）的證據、防跌、何時回診、系統限制。",
     "parameters": {"type": "object", "properties": {"question": {"type": "string", "description": "要查的問題"}},
                    "required": ["question"]}},
    {"name": "weekly_report",
     "description": "產生本週照護週報（Markdown＋圖表＋PDF），回傳檔名與週報內容。",
     "parameters": {"type": "object", "properties": {}}},
]
TOOL_NAMES = {spec["name"] for spec in TOOL_SPECS}
