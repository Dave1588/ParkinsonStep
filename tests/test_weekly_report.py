"""The weekly report: Markdown with the week's numbers, charts, sources and the disclaimer, plus a PDF copy."""

from datetime import date

import pytest

from src.agent.fog_log import ANOMALY_DAY_OFFSET, simulate_log
from src.agent.tools import Toolbox


@pytest.fixture(scope="module")
def report(tmp_path_factory):
    out = tmp_path_factory.mktemp("reports")
    tools = Toolbox(simulate_log(date(2026, 12, 13)), out_dir=out)
    return tools, tools.call("weekly_report", {})


def test_the_weekly_report_is_written_as_markdown_with_its_charts_and_a_pdf(report):
    tools, result = report
    paths = {k: tools.out_dir / v for k, v in result["data"]["files"].items()}
    assert paths["markdown"].name == "weekly_report_2026-12-13.md"
    assert paths["pdf"].read_bytes().startswith(b"%PDF")
    markdown = paths["markdown"].read_text(encoding="utf-8")
    for chart in result["data"]["charts"]:
        assert (tools.out_dir / chart).stat().st_size > 0
        assert f"]({chart})" in markdown


def test_the_weekly_report_states_the_weeks_numbers_and_cites_and_disclaims(report):
    tools, result = report
    markdown = (tools.out_dir / result["data"]["files"]["markdown"]).read_text(encoding="utf-8")
    stats = tools.call("event_stats", {"period": "this_week"})["data"]
    assert f"共凍結 {stats['count']} 次" in markdown
    bad_day = date(2026, 12, 13 - ANOMALY_DAY_OFFSET)
    assert f"{bad_day:%m/%d}" in markdown  # the simulated bad day is reported as an anomaly day
    assert "模擬資料" in markdown
    assert "## 出處" in markdown and "doi.org" in markdown
    assert "不能取代" in markdown  # medical disclaimer
