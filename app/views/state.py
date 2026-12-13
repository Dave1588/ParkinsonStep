"""Objects kept across Streamlit reruns for one browser session."""

import streamlit as st

from src.agent.__main__ import build_agent
from src.agent.agent import CaregiverAgent
from src.dashboard import paths


def agent() -> CaregiverAgent:
    """The caregiver agent over the stored (or freshly simulated) freezing log, built once per session."""
    if "agent" not in st.session_state:
        st.session_state["agent"] = build_agent(db=paths.DB_PATH, out_dir=paths.REPORTS_DIR)
    return st.session_state["agent"]


def mode_label(caregiver: CaregiverAgent) -> str:
    llm = caregiver.llm
    if llm.mode == "gemini":
        return f"Gemini 模式（{llm.model}，function calling）"
    return "離線模式（關鍵字規則選工具；在 .env 設定 GEMINI_API_KEY 可改用 Gemini）"
