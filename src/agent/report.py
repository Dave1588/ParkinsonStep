"""The weekly report: Markdown (with PNG charts) for the dashboard, and a PDF copy drawn with matplotlib.

The PDF needs a Chinese font; Microsoft JhengHei ships with Windows, and the first available of CJK_FONTS is
used (embedded as TrueType so the PDF opens anywhere).
"""

import re
import unicodedata
from pathlib import Path
from typing import TYPE_CHECKING

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

from src.agent.tools import DISCLAIMER, TIMES_OF_DAY  # noqa: E402

if TYPE_CHECKING:
    from src.agent.tools import Toolbox

SIMULATED_NOTE = "本報告的事件為模擬資料（虛擬鞋墊 Demo 只重播數分鐘的資料集，無法形成一週的紀錄）。"
# "Noto Sans CJK JP" is how matplotlib names Debian's fonts-noto-cjk (installed on Streamlit Cloud via packages.txt);
# it covers Traditional Chinese.
CJK_FONTS = ["Microsoft JhengHei", "Noto Sans CJK TC", "Noto Sans TC", "Noto Sans CJK JP", "PMingLiU", "MingLiU"]

# Light-mode palette shared with experiments/figures.py.
ACCENT, MUTED, ALERT = "#257de0", "#b8c9de", "#f47230"
TEXT, TEXT_2, GRID = "#191919", "#666666", "#e3e3e3"
_STYLE = {
    "font.size": 10, "axes.edgecolor": TEXT_2, "axes.labelcolor": TEXT, "axes.titlecolor": TEXT,
    "xtick.color": TEXT_2, "ytick.color": TEXT_2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "figure.dpi": 150, "savefig.bbox": "tight", "pdf.fonttype": 42,
}


def _cjk_font() -> list[str]:
    installed = {f.name for f in font_manager.fontManager.ttflist}
    if not installed.intersection(CJK_FONTS):
        # matplotlib's font cache can predate a font installed later (e.g. packages.txt on Streamlit Cloud):
        # register CJK files found on the system directly.
        for path in font_manager.findSystemFonts():
            if "CJK" in Path(path).name:
                try:
                    font_manager.fontManager.addfont(path)
                except (OSError, RuntimeError, ValueError):
                    continue
        installed = {f.name for f in font_manager.fontManager.ttflist}
    return [name for name in CJK_FONTS if name in installed][:1] + ["DejaVu Sans"]


def write_weekly_report(tools: "Toolbox") -> dict:
    stats = tools.event_stats("this_week")
    dist = tools.distribution("this_week")
    week, spread = stats["data"], dist["data"]
    out = tools.out_dir
    stem = f"weekly_report_{tools.today.isoformat()}"

    knowledge = _advice(tools, spread)
    sources = list(dict.fromkeys(stats["sources"] + dist["sources"] + [x for k in knowledge for x in k["sources"]]))

    charts = {"daily": daily_chart(tools, f"{stem}_daily.png"),
              "distribution": _distribution_chart(spread, out, f"{stem}_distribution.png")}
    with _style():
        lines = _markdown(week, spread, charts, knowledge, sources)
        markdown = "\n".join(lines) + "\n"
        (out / f"{stem}.md").write_text(markdown, encoding="utf-8")
        _pdf(lines, out, out / f"{stem}.pdf")

    files = {"markdown": f"{stem}.md", "pdf": f"{stem}.pdf"}
    summary = (f"已產生 {week['start']} – {week['end']} 的週報：{out / files['markdown']}（PDF：{out / files['pdf']}）。"
               f"{stats['summary']}")
    return {"summary": summary, "data": {"files": files, "charts": list(charts.values()), "markdown": markdown},
            "sources": sources}


def _advice(tools: "Toolbox", spread: dict) -> list[dict]:
    """Knowledge cards that explain this week's pattern: the top situation, home safety, and (if any bad day) when
    to see the doctor. Each is a card found by the same retrieval the chat uses."""
    questions = []
    if spread["by_context"]:
        questions.append(f"為什麼{next(iter(spread['by_context']))}的時候容易凍結？")
    questions.append("家裡要怎麼布置才能防止跌倒？")
    if spread["anomaly_days"]:
        questions.append("凍結變多了，什麼時候應該回診看醫生？")
    found, seen = [], set()
    for question in questions:
        hits = tools.search_knowledge(question, k=1)
        for card in hits["data"]["cards"]:
            if card["id"] not in seen:
                seen.add(card["id"])
                found.append({**card, "sources": hits["sources"]})
    return found


def _style():
    return plt.rc_context({**_STYLE, "font.family": _cjk_font()})


def daily_chart(tools: "Toolbox", name: str) -> str:
    """Bar chart of freezes per day over the last four weeks (this week and anomaly days highlighted); returns
    its file name in tools.out_dir."""
    daily = tools.daily()
    week_start, _ = tools.period_range("this_week")
    anomalies = set(tools.anomaly_days())
    colors = [ALERT if day in anomalies else ACCENT if day >= week_start else MUTED for day in daily.index]
    tools.out_dir.mkdir(parents=True, exist_ok=True)
    with _style():
        fig, ax = plt.subplots(figsize=(8, 2.8))
        ax.bar([f"{day:%m/%d}" for day in daily.index], daily["count"], color=colors, width=0.75)
        ax.set_title("每日凍結次數（最近四週；藍＝本週，橘＝異常日）")
        ax.set_ylabel("次數")
        ax.tick_params(axis="x", labelrotation=90, labelsize=7)
        ax.grid(axis="x", visible=False)
        fig.savefig(tools.out_dir / name)
        plt.close(fig)
    return name


def _distribution_chart(spread: dict, out: Path, name: str) -> str:
    out.mkdir(parents=True, exist_ok=True)
    with _style():
        fig, axes = plt.subplots(1, 2, figsize=(8, 2.8))
        panels = [("本週時段分布", {k: spread["by_time_of_day"].get(k, 0) for k in TIMES_OF_DAY}),
                  ("本週情境分布", spread["by_context"])]
        for ax, (title, counts) in zip(axes, panels):
            ax.barh(list(counts)[::-1], list(counts.values())[::-1], color=ACCENT, height=0.6)
            ax.set_title(title)
            ax.set_xlabel("次數")
            ax.grid(axis="y", visible=False)
        fig.tight_layout()
        fig.savefig(out / name)
        plt.close(fig)
    return name


def _markdown(week: dict, spread: dict, charts: dict, knowledge: list[dict], sources: list[str]) -> list[str]:
    """week = this week's event_stats data, spread = its distribution data."""
    change = week["count"] - week["previous_count"]
    trend = "與上週相同" if change == 0 else f"比上週{'多' if change > 0 else '少'} {abs(change)} 次"
    lines = [f"# ParkinsonStep 照護週報（{week['start']} – {week['end']}）", "", f"> {SIMULATED_NOTE}", "",
             "## 本週摘要", "",
             f"- 本週共凍結 {week['count']} 次（上週 {week['previous_count']} 次，{trend}）。"]
    if week["count"]:
        lines += [f"- 平均每次持續 {week['mean_duration_s']:.1f} 秒；{week['cued_fraction']:.0%} 的凍結有觸發鞋墊提示。"]
    if spread["by_time_of_day"]:
        top_time, top_context = next(iter(spread["by_time_of_day"])), next(iter(spread["by_context"]))
        lines += [f"- 最常發生的時段：{top_time}；最常見的情境：{top_context}。"]
    if spread["anomaly_days"]:
        days = "、".join(f"{x[5:7]}/{x[8:]}" for x in spread["anomaly_days"])
        lines += [f"- 異常日：{days}，凍結次數或持續時間明顯高於最近四週（Isolation Forest）。"]
    else:
        lines += ["- 本週沒有明顯異常的日子。"]
    lines += ["", "## 每日次數", "", f"![每日凍結次數]({charts['daily']})", "",
              "## 時段與情境", "", f"![時段與情境分布]({charts['distribution']})", "",
              "| 時段 | 次數 |", "|---|---|", *[f"| {k} | {v} |" for k, v in spread["by_time_of_day"].items()], "",
              "| 情境 | 次數 |", "|---|---|", *[f"| {k} | {v} |" for k, v in spread["by_context"].items()], ""]
    if knowledge:
        lines += ["## 參考知識", ""]
        for k in knowledge:
            lines += [f"### {k['title']}（`{k['file']}`）", "", k["body"], ""]
    lines += ["## 出處", "", *[f"- {x}" for x in sources], "", "## 免責聲明", "", DISCLAIMER]
    return lines


def _plain(line: str) -> str:
    """A Markdown line as plain text for the PDF."""
    text = line.replace("*", "").replace("`", "")
    if text.startswith("#"):
        text = text.lstrip("#").strip()
    if text.startswith("> "):
        text = text[2:]
    return text


def _wrap(text: str, width: int) -> list[str]:
    """Wrap by display width (CJK characters count as 2 columns)."""
    lines, current, used = [], "", 0
    for ch in text:
        w = 2 if unicodedata.east_asian_width(ch) in "WF" else 1
        if used + w > width:
            lines.append(current)
            current, used = "", 0
        current += ch
        used += w
    return lines + [current]


_PAGE = (8.27, 11.69)  # A4, inches
_MARGIN = 0.05  # top/bottom, figure fraction
_STEP = {"h1": 0.032, "h2": 0.026, "body": 0.0165}  # line advance, figure fraction
_FONT = {"h1": (14, "bold"), "h2": (11, "bold"), "body": (9, "normal")}
_CHART_WIDTH = 0.86  # figure fraction
_IMAGE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")


def _pdf(lines: list[str], out: Path, path: Path) -> None:
    """A4 pages flowing the report top to bottom: text lines, then each chart where the Markdown places it.

    Markdown tables are left out (the charts show the same counts)."""
    blocks = []
    for line in "\n".join(lines).splitlines():
        image = _IMAGE.fullmatch(line.strip())
        if image:
            blocks.append(("image", out / image.group(1)))
        elif not line.startswith("|"):
            style = "h1" if line.startswith("# ") else "h2" if line.startswith(("## ", "### ")) else "body"
            blocks += [(style, part) for part in _wrap(_plain(line), 92)]
    with PdfPages(path) as pdf:
        fig, y = None, 0.0
        for kind, content in blocks:
            if kind == "image":
                pixels = plt.imread(content)
                height = _CHART_WIDTH * _PAGE[0] / _PAGE[1] * pixels.shape[0] / pixels.shape[1]
            else:
                height = _STEP[kind]
            if fig is None or y - height < _MARGIN:
                if fig is not None:
                    pdf.savefig(fig)
                    plt.close(fig)
                fig, y = plt.figure(figsize=_PAGE), 1 - _MARGIN
            if kind == "image":
                ax = fig.add_axes([(1 - _CHART_WIDTH) / 2, y - height, _CHART_WIDTH, height])
                ax.imshow(pixels)
                ax.axis("off")
            else:
                size, weight = _FONT[kind]
                fig.text(0.07, y, content, fontsize=size, fontweight=weight, color=TEXT, va="top")
            y -= height
        pdf.savefig(fig)
        plt.close(fig)
