"""週報: write this week's caregiver report (Markdown + charts + PDF) and show it."""

import re

import streamlit as st

from app.views import state

_IMAGE = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)$")


def render() -> None:
    st.title("週報")
    caregiver = state.agent()
    st.caption("以最近 7 天的照護紀錄（模擬資料）產生週報：次數與趨勢、時段與情境、異常日、相關知識卡、出處與免責聲明。"
               "同一份週報也可以在「照護者對話」問「幫我產生這週的週報」。")
    if st.button("📝 產生本週週報", key="make_report", type="primary"):
        with st.spinner("產生中…"):
            st.session_state["report"] = caregiver.toolbox.weekly_report()
    report = st.session_state.get("report")
    if report is None:
        return

    out = caregiver.toolbox.out_dir
    pdf = out / report["data"]["files"]["pdf"]
    a, b, _ = st.columns([1, 1, 3])
    a.download_button("下載 PDF", pdf.read_bytes(), file_name=pdf.name, mime="application/pdf", key="report_pdf")
    b.download_button("下載 Markdown", report["data"]["markdown"].encode("utf-8"),
                      file_name=report["data"]["files"]["markdown"], mime="text/markdown", key="report_md")
    st.caption(f"已存到 {out}")
    with st.container(border=True):
        _show_markdown(report["data"]["markdown"], out)


def _show_markdown(markdown: str, folder) -> None:
    """The report's Markdown, with its image lines shown from the report folder."""
    block: list[str] = []
    for line in markdown.splitlines():
        image = _IMAGE.match(line.strip())
        if not image:
            block.append(line)
            continue
        st.markdown("\n".join(block))
        block = []
        st.image(str(folder / image.group(2)), caption=image.group(1))
    st.markdown("\n".join(block))
