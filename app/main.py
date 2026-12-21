"""ParkinsonStep dashboard.

    streamlit run app/main.py

Pages: live monitoring of the virtual insole, event history, caregiver chat, weekly report, experiment results.
Runs without hardware or an API key (offline caregiver agent unless GEMINI_API_KEY is set in .env).
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # `streamlit run` puts app/ on the path, not the project root
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

st.set_page_config(page_title="ParkinsonStep", page_icon="👣", layout="wide")

from app.views import chat_view, history_view, live_view, report_view, results_view  # noqa: E402
from src.dashboard import bootstrap  # noqa: E402


@st.cache_resource(show_spinner=False)
def _prepare_demo() -> str:
    """Once per server: download Daphnet and train the detector if this machine lacks them (cloud demo)."""
    return str(bootstrap.ensure_demo_inputs())


if not bootstrap.demo_inputs_ready():
    with st.spinner("第一次啟動：下載 Daphnet 資料集並訓練偵測模型，約需 5 分鐘，請勿關閉頁面…"):
        _prepare_demo()

PAGES = {
    "即時監測": live_view.render,
    "事件歷史": history_view.render,
    "照護者對話": chat_view.render,
    "週報": report_view.render,
    "實驗結果": results_view.render,
}

with st.sidebar:
    st.title("👣 ParkinsonStep")
    st.caption("巴金森氏症步態凍結（FoG）即時偵測與提示")
    page = st.radio("頁面", list(PAGES), key="page")
    st.divider()
    st.caption("無實體硬體：虛擬鞋墊重播 Daphnet 資料集。照護紀錄為模擬資料。"
               "本系統僅供研究與照護參考，不能取代醫師或物理治療師的專業判斷。")

PAGES[page]()
