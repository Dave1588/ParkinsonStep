"""照護者對話: the caregiver agent answers in natural language, with sources and (if medical) a disclaimer."""

import json

import streamlit as st

from app.views import state
from src.agent.agent import DEMO_QUESTIONS, Answer


def render() -> None:
    st.title("照護者對話")
    caregiver = state.agent()
    st.caption(f"{state.mode_label(caregiver)}。數字由工具計算、出處與免責聲明由程式附上；"
               "事件紀錄為模擬資料。")
    history: list[tuple[str, Answer]] = st.session_state.setdefault("chat", [])

    question = None
    with st.expander("示範問題", expanded=True):
        for i, text in enumerate(DEMO_QUESTIONS):
            if st.button(text, key=f"demo_q_{i}"):
                question = text
    typed = st.chat_input("問問看：這週凍結了幾次？多在什麼情境？", key="chat_box")
    question = typed or question
    if question:
        with st.spinner("查詢中…"):
            history.append((question, caregiver.ask(question)))

    for asked, answer in history:
        with st.chat_message("user"):
            st.markdown(asked)
        with st.chat_message("assistant"):
            st.markdown(answer.text)
            tools = "、".join(c.name for c in answer.tool_calls) or "（無）"
            with st.expander(f"{'Gemini' if answer.mode == 'gemini' else '離線'}模式；工具：{tools}"):
                for call in answer.tool_calls:
                    st.code(f"{call.name}({json.dumps(call.args, ensure_ascii=False)})", language="python")
    if history and st.button("清除對話", key="clear_chat"):
        history.clear()
        st.rerun()
