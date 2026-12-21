"""即時監測: start the virtual insole, watch the waveform, the detector's verdict and the cues as they happen."""

import streamlit as st

from app import charts
from src.dashboard import live, paths
from src.dashboard.history import CUE_MODE_LABELS, TRANSPORT_LABELS
from src.stream.demo import LATENCY_BUDGET_MS

SUBJECTS = [f"S{i:02d}" for i in range(1, 11)]
SPEEDS = [1, 2, 5, 10, 20]
STATUS_LABELS = {"idle": "待命", "running": "執行中", "done": "完成", "stopped": "已停止", "error": "錯誤"}
REFRESH_S = 0.5


def render() -> None:
    st.title("即時監測")
    st.caption("虛擬鞋墊以 64 Hz 重播 Daphnet 腳踝加速度（可加速），經 MQTT 送進偵測端："
               "2 秒視窗 → 特徵 → Random Forest → 平滑 → 門檻；警報開始的瞬間觸發提示。LLM 不在這條即時迴路中。")
    monitor: live.LiveMonitor | None = st.session_state.get("monitor")
    running = monitor is not None and monitor.snapshot().status == "running"

    with st.container(border=True):
        a, b, c, d, e = st.columns([1, 2, 1, 1.4, 1.6])
        subject = a.selectbox("受試者", SUBJECTS, key="subject", disabled=running)
        speed = b.select_slider("播放倍速", SPEEDS, value=5, key="speed", disabled=running,
                                help="1 = 真實時間。超過 20 倍速時視窗會排隊等推論，延遲不再代表真實系統。")
        minutes = c.selectbox("播放分鐘", [1, 2, 3, 5], index=2, key="minutes", disabled=running,
                              help="從該受試者第一次凍結前 30 秒開始")
        cue_mode = d.radio("提示方式", list(CUE_MODE_LABELS), format_func=CUE_MODE_LABELS.get, key="cue_mode",
                           horizontal=True, disabled=running)
        transport = e.radio("傳輸", list(TRANSPORT_LABELS), format_func=TRANSPORT_LABELS.get, key="transport", horizontal=True, disabled=running,
                            help="MQTT 啟動內嵌 amqtt broker；失敗時自動退回 in-process queue")
        start, stop, _ = st.columns([1, 1, 4])
        if start.button("▶ 開始", key="start", type="primary", disabled=running, width="stretch"):
            try:
                recording, bundle = live.load_demo_inputs(subject, minutes)
            except live.MissingInputs as error:
                st.error(str(error))
            else:
                monitor = live.LiveMonitor(recording, bundle, db=paths.DB_PATH, speed=speed, cue_mode=cue_mode,
                                           force_queue=transport == "queue")
                monitor.start()
                st.session_state["monitor"] = monitor
                st.session_state["monitor_settings"] = {"threshold": bundle["threshold"], "step_s": bundle["step_s"],
                                                        "fs": bundle["fs"], "cue_mode": cue_mode}
                running = True
        if stop.button("■ 停止", key="stop", disabled=not running, width="stretch"):
            monitor.stop()
            running = not monitor.wait(5)  # still draining: keep the controls locked and the panel refreshing

    if monitor is None:
        st.info("選好受試者與倍速後按「開始」。建議 S01、5 倍速：約 36 秒播完 3 分鐘資料，可看到多次凍結與提示。（雲端 Demo 主機 CPU 較慢，10 倍速以上視窗會排隊，延遲不代表真實系統。）")
        return
    if running:
        _live_panel()
    else:
        _panel(monitor.snapshot())


@st.fragment(run_every=REFRESH_S)
def _live_panel() -> None:
    snap = st.session_state["monitor"].snapshot()
    _panel(snap)
    if snap.status != "running":
        st.rerun()  # re-enable the controls


def _panel(snap: live.Snapshot) -> None:
    settings = st.session_state["monitor_settings"]
    decisions = snap.decisions
    latest = decisions.iloc[-1] if len(decisions) else None

    m = st.columns(5)
    m[0].metric("狀態", STATUS_LABELS[snap.status])
    m[1].metric("進度", f"{snap.progress:.0%}")
    m[2].metric("凍結機率（平滑）", "—" if latest is None else f"{latest['smoothed']:.2f}",
                help=f"≥ {settings['threshold']:.2f} 即警報")
    m[3].metric("提示次數", len(snap.cues))
    m[4].metric("延遲 p95", "—" if latest is None else f"{decisions['latency_ms'].quantile(0.95):.0f} ms",
                help="量測到判斷（有提示時到提示發出）")

    if latest is not None and latest["alarm"] and snap.status == "running":
        st.error(f"偵測到步態凍結：警報中（警報開始時已{CUE_MODE_LABELS[settings['cue_mode']]}提示一次，見提示紀錄）",
                 icon="🚨")
    elif latest is not None and snap.status == "running":
        st.success("步態正常，未提示", icon="✅")

    if snap.status == "error":
        st.error(f"串流發生錯誤：{snap.error}")
    elif snap.summary is not None:
        s = snap.summary
        verdict = "符合" if s["latency_max_ms"] is not None and s["latency_max_ms"] < LATENCY_BUDGET_MS else "超過"
        latency = ("" if not s["n_windows"] else
                   f"；端到端延遲 p50 {s['latency_p50_ms']:.1f}、p95 {s['latency_p95_ms']:.1f}、"
                   f"max {s['latency_max_ms']:.1f} ms → {verdict} < 1 秒要求")
        word = "已停止" if s["stopped"] else "完成"
        st.success(f"{word}（session {s['session_id']}）：傳輸 {TRANSPORT_LABELS.get(s['transport'], s['transport'])}，"
                   f"{s['n_windows']} 個視窗、{s['n_cues']} 次提示{latency}。到「事件歷史」看每次提示是否正確。")

    left, right = st.columns([3, 2])
    with left:
        st.subheader("腳踝加速度（最近 10 秒）")
        if len(snap.samples):
            st.altair_chart(charts.waveform(snap.samples, settings["fs"]), width="stretch")
            st.caption("灰底＝資料集標註的真實凍結（偵測端看不到這個標註，只用來對照）。")
        st.subheader("凍結機率")
        if len(decisions):
            cue_times = decisions.loc[decisions["cue"], "t_end_s"]
            st.altair_chart(charts.probability(decisions, threshold=settings["threshold"],
                                               step_s=settings["step_s"], cue_times=cue_times),
                            width="stretch")
            st.caption(charts.probability_caption(settings["threshold"]))
    with right:
        st.subheader("提示紀錄")
        if not snap.cues:
            st.caption("尚未觸發提示。")
        for text in reversed(snap.cues[-12:]):
            st.markdown(f"- {text.removeprefix('>>> ')}")
