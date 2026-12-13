"""Run every ticket-03 experiment: four baselines, parameter sweeps, final model.

Usage:  python -m experiments.run_all

Writes result tables (CSV + results/summary.md) and figures (PNG) to results/,
and the deployable detector to models/fog_detector.joblib. Everything is
Leave-One-Subject-Out with a fixed seed; rerunning gives identical numbers.
"""

import json
import time
from collections.abc import Callable
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from experiments import figures
from src.daphnet import FS, fetch_dataset, load_all
from src.detection import alarms_from_probabilities, make_detector
from src.evaluation import Evaluation, evaluate, loso_probabilities
from src.features import FEATURE_COLUMNS, extract_windows

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
MODEL_PATH = ROOT / "models" / "fog_detector.joblib"

SEED = 42
WINDOW_S, STEP_S = 2.0, 0.5
THRESHOLD = 0.5  # probability threshold of the ML detectors
SMOOTHING = 4  # windows (= 2 s at a 0.5 s step), fixed before looking at results

WINDOW_SWEEP = [1.0, 2.0, 3.0, 4.0]
SMOOTHING_SWEEP = [1, 2, 3, 4, 6, 8, 12]
THRESHOLD_SWEEP = [round(t, 2) for t in np.arange(0.1, 0.91, 0.05)]

# method -> (detector, smoothing windows)
BASELINES = {
    "FI threshold": ("freeze_index", 1),
    "Logistic Regression": ("logistic_regression", 1),
    "Random Forest": ("random_forest", 1),
    "RF + smoothing": ("random_forest", SMOOTHING),
}
HEADLINE = ["sensitivity", "specificity", "precision", "f1", "event_sensitivity",
            "latency_median_s", "latency_mean_s", "false_alarms_per_hour"]


def _detector(name: str) -> Callable[[], object]:
    return lambda: make_detector(name, seed=SEED)


def _row(evaluation: Evaluation, **keys) -> dict:
    return {**keys, **evaluation.summary()}


def run_baselines(windows: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray]:
    """Pooled and per-subject metrics of the four baselines, plus the RF LOSO probabilities."""
    probs = {name: loso_probabilities(windows, _detector(name), FEATURE_COLUMNS)
             for name in {d for d, _ in BASELINES.values()}}
    summary, per_subject = [], []
    for method, (detector, k) in BASELINES.items():
        alarms = alarms_from_probabilities(windows, probs[detector], threshold=THRESHOLD, smoothing=k)
        result = evaluate(windows, alarms, window_s=WINDOW_S)
        summary.append(_row(result, method=method))
        per_subject.append(result.subjects.reset_index().assign(method=method))
    return pd.DataFrame(summary), pd.concat(per_subject, ignore_index=True), probs["random_forest"]


def sweep_smoothing_and_threshold(windows: pd.DataFrame, rf_probs: np.ndarray) -> tuple[pd.DataFrame, pd.DataFrame]:
    def score(k: int, t: float) -> Evaluation:
        alarms = alarms_from_probabilities(windows, rf_probs, threshold=t, smoothing=k)
        return evaluate(windows, alarms, window_s=WINDOW_S)

    smoothing = pd.DataFrame([_row(score(k, THRESHOLD), smoothing_windows=k, smoothing_s=k * STEP_S)
                              for k in SMOOTHING_SWEEP])
    threshold = pd.DataFrame([_row(score(SMOOTHING, t), threshold=t) for t in THRESHOLD_SWEEP])
    return smoothing, threshold


def sweep_window(windows_by_length: dict[float, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for window_s in WINDOW_SWEEP:
        windows = windows_by_length[window_s]
        probs = loso_probabilities(windows, _detector("random_forest"), FEATURE_COLUMNS)
        alarms = alarms_from_probabilities(windows, probs, threshold=THRESHOLD, smoothing=SMOOTHING)
        rows.append(_row(evaluate(windows, alarms, window_s=window_s), window_s=window_s))
    return pd.DataFrame(rows)


def train_final_model(windows: pd.DataFrame) -> pd.Series:
    """Fit the full system on every subject, save it for the live stream, return feature importances."""
    model = make_detector("random_forest", seed=SEED).fit(windows[FEATURE_COLUMNS], windows["label"])
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({
        "model": model, "feature_columns": FEATURE_COLUMNS,
        "window_s": WINDOW_S, "step_s": STEP_S, "fs": FS,
        "threshold": THRESHOLD, "smoothing_windows": SMOOTHING, "seed": SEED,
        "trained_on": sorted(windows["subject"].unique()),
    }, MODEL_PATH)
    return pd.Series(model.feature_importances_, index=FEATURE_COLUMNS).sort_values(ascending=False)


def _md_table(df: pd.DataFrame, digits=3) -> str:
    def fmt(v):
        if isinstance(v, (float, np.floating)):
            return "—" if np.isnan(v) else f"{v:.{digits}f}"
        return str(v)
    lines = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    lines += ["| " + " | ".join(fmt(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines)


def write_summary(baselines: pd.DataFrame, per_subject: pd.DataFrame, smoothing_sweep: pd.DataFrame,
                  threshold_sweep: pd.DataFrame, window_sweep: pd.DataFrame, importance: pd.Series,
                  windows: pd.DataFrame) -> None:
    sections = [
        "# 實驗結果（ticket 03）",
        "由 `python -m experiments.run_all` 產生，請勿手改。評估規則見 `docs/adr/0002-evaluation-protocol.md`。",
        "\n".join([
            f"- 資料：Daphnet 腳踝三軸，{len(windows)} 個視窗（{int(windows['label'].sum())} FoG），"
            f"{windows['subject'].nunique()} 位受試者；視窗 {WINDOW_S:g} s、步長 {STEP_S:g} s。",
            f"- 驗證：Leave-One-Subject-Out；seed = {SEED}；ML 門檻 = {THRESHOLD}；平滑 = {SMOOTHING} 視窗"
            f"（{SMOOTHING * STEP_S:g} s 因果移動平均）。",
            "- 無 FoG 的受試者（S04、S10）不影響 sensitivity；其誤判視窗計入 specificity、precision／F1 與誤報率（各受試者表中 sensitivity、F1 為 —）。",
            "- FI threshold = Moore et al. (2008) 的 Freeze Index 規則加上 Bächlin et al. (2010) 的 0.5–8 Hz 功率門檻（排除靜止站立）；兩個門檻在每一折的訓練受試者上以 grid search 取最佳 F1。",
        ]),
        "## 四組 Baseline（LOSO 合併）", _md_table(baselines[["method", *HEADLINE]]),
        "## 各受試者（RF + smoothing）",
        _md_table(per_subject.loc[per_subject["method"] == "RF + smoothing",
                                  ["subject", "windows", "events", "sensitivity", "specificity", "f1",
                                   "event_sensitivity", "latency_median_s", "false_alarms_per_hour"]]),
        "## 參數分析：視窗長度（RF + smoothing）",
        "各視窗長度依自己的視窗重新多數決標籤、重新切事件，因此各列的真值（視窗數、事件集合）不完全相同；平滑固定 2 s。",
        _md_table(window_sweep[["window_s", *HEADLINE]]),
        "## 參數分析：平滑長度（RF，2 s 視窗）", _md_table(smoothing_sweep[["smoothing_windows", "smoothing_s", *HEADLINE]]),
        "## 參數分析：機率門檻（RF + smoothing）", _md_table(threshold_sweep[["threshold", *HEADLINE]]),
        "## Feature Importance（最終模型，前 10）",
        _md_table(importance.head(10).rename_axis("feature").reset_index(name="importance"), digits=4),
    ]
    (RESULTS / "summary.md").write_text("\n\n".join(sections) + "\n", encoding="utf-8")


def main() -> None:
    started = time.perf_counter()
    RESULTS.mkdir(exist_ok=True)
    dataset_dir = fetch_dataset(ROOT / "data" / "raw")
    recording = load_all(dataset_dir)
    windows_by_length = {w: extract_windows(recording, FS, window_s=w, step_s=STEP_S) for w in WINDOW_SWEEP}
    windows = windows_by_length[WINDOW_S]

    print("baselines ...", flush=True)
    baselines, per_subject, rf_probs = run_baselines(windows)
    print(baselines[["method", *HEADLINE]].to_string(index=False), flush=True)
    print("sweeps ...", flush=True)
    smoothing_sweep, threshold_sweep = sweep_smoothing_and_threshold(windows, rf_probs)
    window_sweep = sweep_window(windows_by_length)
    print("final model ...", flush=True)
    importance = train_final_model(windows)

    baselines.to_csv(RESULTS / "baselines.csv", index=False)
    per_subject.to_csv(RESULTS / "per_subject.csv", index=False)
    smoothing_sweep.to_csv(RESULTS / "sweep_smoothing.csv", index=False)
    threshold_sweep.to_csv(RESULTS / "sweep_threshold.csv", index=False)
    window_sweep.to_csv(RESULTS / "sweep_window.csv", index=False)
    importance.rename_axis("feature").reset_index(name="importance").to_csv(
        RESULTS / "feature_importance.csv", index=False)

    figures.baselines(baselines, windows["subject"].nunique(), RESULTS / "baselines.png")
    figures.confusion_matrices(baselines, RESULTS / "confusion_matrices.png")
    figures.feature_importance(importance, RESULTS / "feature_importance.png")
    figures.sweep(window_sweep, "window_s", "Window length (s)", WINDOW_S, RESULTS / "sweep_window.png")
    figures.sweep(smoothing_sweep, "smoothing_s", "Smoothing length (s)", SMOOTHING * STEP_S,
                  RESULTS / "sweep_smoothing.png")
    figures.sweep(threshold_sweep, "threshold", "Probability threshold", THRESHOLD, RESULTS / "sweep_threshold.png")

    elapsed = time.perf_counter() - started
    write_summary(baselines, per_subject, smoothing_sweep, threshold_sweep, window_sweep, importance, windows)
    (RESULTS / "run_config.json").write_text(json.dumps({
        "seed": SEED, "window_s": WINDOW_S, "step_s": STEP_S, "threshold": THRESHOLD,
        "smoothing_windows": SMOOTHING, "window_sweep": WINDOW_SWEEP, "smoothing_sweep": SMOOTHING_SWEEP,
        "threshold_sweep": THRESHOLD_SWEEP, "baselines": {m: list(v) for m, v in BASELINES.items()},
    }, indent=2), encoding="utf-8")
    print(f"done in {elapsed:.0f} s -> {RESULTS}, model -> {MODEL_PATH}")


if __name__ == "__main__":
    main()
