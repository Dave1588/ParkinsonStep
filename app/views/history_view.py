"""事件歷史: the live-demo sessions and their cues, and the (simulated) four-week caregiver log."""

import pandas as pd
import streamlit as st

from app import charts
from app.views import state
from src.agent.tools import TIMES_OF_DAY
from src.dashboard import paths
from src.dashboard.history import cue_table, session_table
from src.stream.store import EventStore


def render() -> None:
    st.title("事件歷史")
    demo, log = st.tabs(["即時 Demo 紀錄", "照護紀錄（模擬 4 週）"])
    with demo:
        _demo_sessions()
    with log:
        _caregiver_log()


def _demo_sessions() -> None:
    with EventStore(paths.DB_PATH) as store:
        sessions, cues = store.sessions(), store.cues()
        table = session_table(sessions, cues)
        st.caption("每次在「即時監測」按開始就是一個 session。提示「正確」＝警報期間碰到資料集標註的真實凍結，"
                   "否則為誤報（事件層級規則，同 docs/adr/0002-evaluation-protocol.md）。")
        st.dataframe(table, hide_index=True, width="stretch")
        if table.empty:
            st.info("還沒有 Demo 紀錄：到「即時監測」開始一次虛擬鞋墊串流。")
            return
        labels = table.set_index("編號")
        chosen = st.selectbox("查看 session", table["編號"], key="history_session",
                              format_func=lambda i: f"#{i}　{labels.loc[i, '受試者']}　{labels.loc[i, '開始時間']}")
        windows = store.windows(int(chosen))
        chosen_cues = cues[cues["session_id"] == chosen]

    session = sessions.set_index("id").loc[chosen]
    a, b, c, d = st.columns(4)
    a.metric("提示", len(chosen_cues))
    b.metric("正確提示", int(chosen_cues["touched_fog"].sum()))
    c.metric("誤報", int((~chosen_cues["touched_fog"]).sum()))
    d.metric("延遲 max", "—" if pd.isna(session["latency_max_ms"]) else f"{session['latency_max_ms']:.0f} ms")
    if len(windows):
        step_s = float(windows["t_end_s"].diff().median()) if len(windows) > 1 else 0.5
        threshold = paths.run_config().get("threshold")  # what experiments.run_all trained the detector with
        st.altair_chart(charts.probability(windows, threshold=threshold, step_s=step_s,
                                           cue_times=chosen_cues["t_end_s"]), width="stretch")
        st.caption(charts.probability_caption(threshold))
    st.dataframe(cue_table(chosen_cues), hide_index=True, width="stretch")


def _caregiver_log() -> None:
    toolbox = state.agent().toolbox
    st.caption("照護者與治療師看的是長期紀錄。虛擬鞋墊 Demo 只重播幾分鐘，無法形成一週的日期與時段，"
               "因此這裡是以固定 seed 產生的 4 週模擬紀錄（python -m src.agent.simulate），不是真實病人資料。")
    stats = toolbox.event_stats("this_week")["data"]
    spread = toolbox.distribution("this_week")["data"]
    a, b, c, d = st.columns(4)
    a.metric("本週凍結", stats["count"], delta=stats["count"] - stats["previous_count"], delta_color="inverse",
             help="與上週相比")
    b.metric("平均持續", "—" if stats["mean_duration_s"] is None else f"{stats['mean_duration_s']:.1f} 秒")
    c.metric("有提示的比例", "—" if stats["cued_fraction"] is None else f"{stats['cued_fraction']:.0%}")
    d.metric("本週異常日", len(spread["anomaly_days"]),
             help="Isolation Forest（最近 28 天的每日次數與平均持續時間）")

    week_start, _ = toolbox.period_range("this_week")
    st.subheader("每日凍結次數（最近四週）")
    st.altair_chart(charts.daily_counts(toolbox.daily(), week_start=week_start, anomalies=set(toolbox.anomaly_days())),
                    width="stretch")
    left, right = st.columns(2)
    left.altair_chart(charts.counts_bar({k: spread["by_time_of_day"].get(k, 0) for k in TIMES_OF_DAY}, "本週時段分布"),
                      width="stretch")
    right.altair_chart(charts.counts_bar(spread["by_context"], "本週情境分布"), width="stretch")

    st.subheader("最近的凍結紀錄")
    recent = toolbox.log.iloc[::-1].head(30)
    st.dataframe(pd.DataFrame({
        "時間": recent["occurred_at"].dt.strftime("%Y-%m-%d %H:%M"),
        "情境": recent["context"],
        "持續 (秒)": recent["duration_s"].round(1),
        "鞋墊提示": recent["cued"].map({True: "有", False: "無"}),
    }), hide_index=True, width="stretch")
