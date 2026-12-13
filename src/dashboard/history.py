"""Tables for the dashboard's event history, built from the live demo's event database (`stream.store`).

A cue is correct when its alarm touched real freezing and a false alarm otherwise, the event-level rule of
docs/adr/0002-evaluation-protocol.md that `EventStore` already applies (`touched_fog`).
"""

import pandas as pd

TRANSPORT_LABELS = {"mqtt": "MQTT", "queue": "in-process queue"}
CUE_MODE_LABELS = {"vibration": "震動", "voice": "語音"}
CORRECT, FALSE_ALARM = "正確（警報期間有真實凍結）", "誤報"

SESSION_COLUMNS = ["編號", "受試者", "開始時間", "倍速", "傳輸", "提示方式", "視窗數", "提示數", "正確提示", "誤報",
                   "延遲 p50 (ms)", "延遲 p95 (ms)", "延遲 max (ms)"]
CUE_COLUMNS = ["提示時間", "受試者", "錄製時間 (s)", "警報持續到 (s)", "平滑機率", "延遲 (ms)", "提示方式", "判定"]


def _clock(iso: pd.Series) -> pd.Series:
    """'2026-12-14T10:31:05.123+08:00' -> '2026-12-14 10:31:05'."""
    return iso.fillna("").str.slice(0, 19).str.replace("T", " ")


def session_table(sessions: pd.DataFrame, cues: pd.DataFrame) -> pd.DataFrame:
    """One row per demo session, newest first, with its correct cues and false alarms."""
    if sessions.empty:
        return pd.DataFrame(columns=SESSION_COLUMNS)
    tally = cues.groupby("session_id")["touched_fog"].agg(correct="sum", total="count")
    tally = tally.reindex(sessions["id"], fill_value=0).to_numpy()
    table = pd.DataFrame({
        "編號": sessions["id"],
        "受試者": sessions["subject"],
        "開始時間": _clock(sessions["started_at"]),
        "倍速": sessions["speed"],
        "傳輸": sessions["transport"].map(TRANSPORT_LABELS).fillna(sessions["transport"]),
        "提示方式": sessions["cue_mode"].map(CUE_MODE_LABELS).fillna(sessions["cue_mode"]),
        "視窗數": sessions["n_windows"].fillna(0).astype(int),
        "提示數": tally[:, 1].astype(int),
        "正確提示": tally[:, 0].astype(int),
        "誤報": (tally[:, 1] - tally[:, 0]).astype(int),
        "延遲 p50 (ms)": sessions["latency_p50_ms"].round(1),
        "延遲 p95 (ms)": sessions["latency_p95_ms"].round(1),
        "延遲 max (ms)": sessions["latency_max_ms"].round(1),
    })
    return table.iloc[::-1].reset_index(drop=True)


def cue_table(cues: pd.DataFrame) -> pd.DataFrame:
    """One row per cue in firing order, labelled correct or false alarm."""
    if cues.empty:
        return pd.DataFrame(columns=CUE_COLUMNS)
    return pd.DataFrame({
        "提示時間": _clock(cues["occurred_at"]),
        "受試者": cues["subject"],
        "錄製時間 (s)": cues["t_end_s"].round(2),
        "警報持續到 (s)": cues["alarm_until_t_s"].round(2),
        "平滑機率": cues["smoothed"].round(2),
        "延遲 (ms)": cues["latency_ms"].round(1),
        "提示方式": cues["cue_mode"].map(CUE_MODE_LABELS).fillna(cues["cue_mode"]),
        "判定": cues["touched_fog"].map({True: CORRECT, False: FALSE_ALARM}),
    }).reset_index(drop=True)
