"""The caregiver agent's tools, on a small hand-made freezing log whose answers are known."""

import pandas as pd
import pytest

from src.agent.tools import Toolbox


def _log(rows):
    return pd.DataFrame(rows, columns=["occurred_at", "context", "duration_s", "cued"]).assign(
        occurred_at=lambda d: pd.to_datetime(d["occurred_at"]), source="simulated")


# "This week" is the 7 days ending on the log's last day, 2026-12-13: 12-07 .. 12-13.
LOG = _log([
    ("2026-11-30 07:10", "轉身", 4.0, True),        # last week (11-30 .. 12-06)
    ("2026-12-07 07:30", "轉身", 3.0, True),        # this week, 清晨
    ("2026-12-09 18:00", "通過門口", 6.0, False),   # this week, 傍晚
    ("2026-12-13 07:45", "轉身", 9.0, True),        # this week, 清晨
])


@pytest.fixture
def tools(tmp_path):
    return Toolbox(LOG, out_dir=tmp_path)


def test_event_stats_counts_this_weeks_freezes_and_compares_with_last_week(tools):
    stats = tools.call("event_stats", {"period": "this_week"})
    assert stats["data"]["count"] == 3
    assert stats["data"]["previous_count"] == 1
    assert stats["data"]["mean_duration_s"] == pytest.approx(6.0)
    assert stats["data"]["cued_fraction"] == pytest.approx(2 / 3)
    assert stats["data"]["start"] == "2026-12-07" and stats["data"]["end"] == "2026-12-13"
    assert "3 次" in stats["summary"]


def test_distribution_counts_freezes_by_time_of_day_and_by_context(tools):
    dist = tools.call("distribution", {"period": "this_week"})
    assert dist["data"]["by_time_of_day"] == {"清晨": 2, "傍晚": 1}
    assert dist["data"]["by_context"] == {"轉身": 2, "通過門口": 1}
    assert "清晨" in dist["summary"] and "轉身" in dist["summary"]


def test_distribution_flags_the_day_with_unusually_many_long_freezes(tmp_path):
    days = pd.date_range("2026-11-16", "2026-12-13", freq="D")  # 4 weeks
    rows = [(day + pd.Timedelta(hours=8 + 3 * i), "轉身", 3.0 + (k + i) % 3, True)
            for k, day in enumerate(days) for i in range(3 + k % 2)]
    rows += [(pd.Timestamp("2026-12-10") + pd.Timedelta(hours=6, minutes=20 * i), "起步", 20.0, True)
             for i in range(14)]
    dist = Toolbox(_log(rows), out_dir=tmp_path).call("distribution", {"period": "this_week"})
    assert dist["data"]["anomaly_days"] == ["2026-12-10"]
    assert "12/10" in dist["summary"]


def test_distribution_reports_no_anomaly_days_when_the_log_is_too_short(tools):
    assert tools.call("distribution", {"period": "this_week"})["data"]["anomaly_days"] == []


def test_query_events_lists_the_most_recent_freezes_in_a_context_first(tools):
    found = tools.call("query_events", {"period": "last_4_weeks", "context": "轉身", "limit": 2})
    assert [e["occurred_at"] for e in found["data"]["events"]] == ["2026-12-13 07:45", "2026-12-07 07:30"]
    assert found["data"]["total"] == 3
    assert found["data"]["events"][0] == {"occurred_at": "2026-12-13 07:45", "context": "轉身",
                                          "duration_s": 9.0, "cued": True}


def test_search_knowledge_returns_cards_with_their_sources_and_medical_flag(tools):
    found = tools.call("search_knowledge", {"question": "鞋墊的震動提示真的有用嗎？"})
    top = found["data"]["cards"][0]
    assert top["id"] == "cueing-tactile"
    assert top["medical"] is True
    assert any("doi.org" in s for s in found["sources"])


def test_search_knowledge_says_so_when_no_card_matches(tools):
    found = tools.call("search_knowledge", {"question": "xyzzy"})
    assert found["data"]["cards"] == [] and found["sources"] == []
    assert "找不到" in found["summary"]


def test_event_stats_draws_the_daily_counts_chart(tools):
    chart = tools.call("event_stats", {"period": "this_week"})["data"]["chart"]
    assert (tools.out_dir / chart).read_bytes().startswith(b"\x89PNG")


def test_only_the_five_tools_can_be_called(tools):
    with pytest.raises(ValueError):
        tools.call("anomaly_days", {})
    with pytest.raises(ValueError):
        tools.call("event_stats", {"period": "yesterday"})


def test_old_history_does_not_make_a_sparse_recent_month_judgeable(tmp_path):
    old = [(pd.Timestamp("2026-08-01") + pd.Timedelta(days=i, hours=9), "轉身", 3.0, True) for i in range(30)]
    recent = [(pd.Timestamp("2026-12-13 09:00") - pd.Timedelta(days=i), "轉身", 3.0, True) for i in range(5)]
    recent += [(pd.Timestamp("2026-12-10 10:00") + pd.Timedelta(minutes=10 * i), "起步", 30.0, True) for i in range(10)]
    dist = Toolbox(_log(old + recent), out_dir=tmp_path).call("distribution", {"period": "this_week"})
    assert dist["data"]["anomaly_days"] == []
