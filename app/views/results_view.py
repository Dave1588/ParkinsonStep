"""實驗結果: the Leave-One-Subject-Out baselines and parameter sweeps from `python -m experiments.run_all`."""

import pandas as pd
import streamlit as st

from src.dashboard import paths

METRICS = {"sensitivity": "Sensitivity", "specificity": "Specificity", "precision": "Precision", "f1": "F1",
           "event_sensitivity": "事件偵測率", "latency_median_s": "偵測延遲中位數 (s)",
           "false_alarms_per_hour": "誤報／小時"}
FIGURES = [
    ("baselines.png", "四組 Baseline 比較"),
    ("confusion_matrices.png", "Confusion Matrix"),
    ("feature_importance.png", "Feature Importance（最終 RF）"),
    ("sweep_window.png", "參數分析：視窗長度"),
    ("sweep_smoothing.png", "參數分析：平滑長度"),
    ("sweep_threshold.png", "參數分析：機率門檻"),
]


def _metrics(table: pd.DataFrame, key: str, title: str) -> pd.DataFrame:
    shown = table[[key, *METRICS]].rename(columns={key: title, **METRICS})
    return shown.round(3)


def render() -> None:
    st.title("實驗結果")
    results = paths.RESULTS_DIR
    baselines = results / "baselines.csv"
    if not baselines.exists():
        st.warning("還沒有實驗結果，請先執行：python -m experiments.run_all")
        return
    config = paths.run_config()
    st.caption(f"Daphnet 腳踝三軸、10 位受試者、Leave-One-Subject-Out；視窗 {config.get('window_s', '?')} s、"
               f"步長 {config.get('step_s', '?')} s、門檻 {config.get('threshold', '?')}、"
               f"平滑 {config.get('smoothing_windows', '?')} 視窗、seed {config.get('seed', '?')}。"
               "所有數字由 python -m experiments.run_all 實跑產生（results/）。")

    st.subheader("四組 Baseline（LOSO 合併）")
    table = pd.read_csv(baselines)
    st.dataframe(_metrics(table, "method", "方法"), hide_index=True, width="stretch")
    by_method = table.set_index("method")
    if {"Random Forest", "RF + smoothing"} <= set(by_method.index):
        rf, full = by_method.loc["Random Forest"], by_method.loc["RF + smoothing"]
        st.caption(f"平滑的效果（Random Forest → RF + smoothing）：F1 {rf['f1']:.3f} → {full['f1']:.3f}、"
                   f"誤報 {rf['false_alarms_per_hour']:.0f} → {full['false_alarms_per_hour']:.0f} 次／小時，"
                   f"偵測延遲中位數 {rf['latency_median_s']:.2f} → {full['latency_median_s']:.2f} 秒。")

    per_subject = results / "per_subject.csv"
    if per_subject.exists():
        st.subheader("各受試者")
        subjects = pd.read_csv(per_subject)
        method = st.selectbox("方法", subjects["method"].unique()[::-1], key="results_method")
        st.dataframe(_metrics(subjects[subjects["method"] == method], "subject", "受試者"), hide_index=True,
                     width="stretch")
        no_freezes = sorted(subjects.loc[subjects["events"] == 0, "subject"].unique())
        if no_freezes:
            st.caption(f"{'、'.join(no_freezes)} 沒有凍結事件，sensitivity 與 F1 不計（空白）。")

    st.subheader("圖")
    shown = [(results / name, title) for name, title in FIGURES if (results / name).exists()]
    for i in range(0, len(shown), 2):
        for column, (path, title) in zip(st.columns(2), shown[i:i + 2]):
            column.image(str(path), caption=title, width="stretch")
