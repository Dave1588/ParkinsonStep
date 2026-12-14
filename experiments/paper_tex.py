"""LaTeX numbers and tables for the paper, generated from results/.

Usage:  python -m experiments.paper_tex

Writes paper/generated/results.tex and copies the result figures to
paper/figures/. The paper prints every experimental number through \\res{key}
(e.g. \\res{rfs/f1}) or the generated tables, so it cannot drift from results/
(tests/test_paper_tex.py checks the generated files are current).
Rerun after python -m experiments.run_all.
"""

import re
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
OUTPUT = ROOT / "paper" / "generated" / "results.tex"
FIGURES = ROOT / "paper" / "figures"  # Overleaf needs the figures inside the project
RESULT_FIGURES = ["baselines.png", "confusion_matrices.png", "feature_importance.png",
                  "sweep_threshold.png", "sweep_smoothing.png", "sweep_window.png"]

MAIN = "RF + smoothing"  # the full system; its parameters were fixed before the results (ADR 0002)
METHODS = {"FI threshold": "fi", "Logistic Regression": "lr", "Random Forest": "rf", MAIN: "rfs"}
METRICS = {  # column -> (key, decimals)
    "sensitivity": ("sens", 3), "specificity": ("spec", 3), "precision": ("prec", 3), "f1": ("f1", 3),
    "event_sensitivity": ("evsens", 3), "latency_median_s": ("latmed", 3), "latency_mean_s": ("latmean", 3),
    "false_alarms_per_hour": ("fah", 1),
}
COUNTS = {"events": "events", "detected_events": "detected", "false_alarms": "fa", "fp": "fpwin"}
MAIN_THRESHOLD = 0.5


def window_key(window_s: float) -> str:
    return f"win{window_s:g}"


def smoothing_key(windows: float) -> str:
    return f"sm{int(windows)}"


def threshold_key(threshold: float) -> str:
    return f"thr{threshold:g}"


def _int(value: float) -> str:
    return f"{int(round(value)):,}".replace(",", "{,}")


def _row_macros(prefix: str, row: pd.Series) -> dict[str, str]:
    out = {}
    for col, (key, decimals) in METRICS.items():
        if pd.notna(row[col]):
            out[f"{prefix}/{key}"] = f"{row[col]:.{decimals}f}"
    for col, key in COUNTS.items():
        if pd.notna(row[col]):
            out[f"{prefix}/{key}"] = _int(row[col])
    return out


def _load(results_dir: Path) -> dict[str, pd.DataFrame]:
    names = ["baselines", "per_subject", "sweep_window", "sweep_smoothing", "sweep_threshold", "feature_importance"]
    tables = {name: pd.read_csv(results_dir / f"{name}.csv") for name in names}
    tables["per_subject"] = tables["per_subject"][tables["per_subject"]["method"] == MAIN]
    return tables


def _best_threshold(sweep: pd.DataFrame) -> pd.Series:
    """The threshold with the highest F1 — known only after looking at the results."""
    return sweep.loc[sweep["f1"].idxmax()]


def _macros(t: dict[str, pd.DataFrame]) -> dict[str, str]:
    out: dict[str, str] = {}
    for _, row in t["baselines"].iterrows():
        out.update(_row_macros(METHODS[row["method"]], row))

    main = t["baselines"].set_index("method").loc[MAIN]
    fog_windows = main["tp"] + main["fn"]
    out.update({
        "data/windows": _int(main["windows"]),
        "data/fogwindows": _int(fog_windows),
        "data/fogpct": f"{100 * fog_windows / main['windows']:.1f}",
        "data/events": _int(main["events"]),
        "data/hours": f"{main['hours']:.2f}",
        "data/subjects": _int(t["per_subject"]["subject"].nunique()),
    })

    for _, row in t["per_subject"].iterrows():
        out.update(_row_macros(row["subject"], row))
    for _, row in t["sweep_window"].iterrows():
        out.update(_row_macros(window_key(row["window_s"]), row))
    for _, row in t["sweep_smoothing"].iterrows():
        out.update(_row_macros(smoothing_key(row["smoothing_windows"]), row))
    for _, row in t["sweep_threshold"].iterrows():
        out.update(_row_macros(threshold_key(row["threshold"]), row))
    best = _best_threshold(t["sweep_threshold"])
    out.update(_row_macros("thrbest", best))
    out["thrbest/value"] = f"{best['threshold']:.2f}"
    for _, row in t["feature_importance"].iterrows():
        out[f"imp/{row['feature']}"] = f"{row['importance']:.3f}"
    return out


def macros(results_dir: Path = RESULTS) -> dict[str, str]:
    """Every experimental number of the paper, keyed as used in \\res{key}."""
    return _macros(_load(results_dir))


TABLE_COLUMNS = ["sens", "spec", "prec", "f1", "evsens", "latmed", "fah"]
METRIC_HEADER = "Sens. & Spec. & Prec. & F1 & 事件偵測率 & 延遲中位數 (s) & 誤報／小時"
DASH = "---"


def _cells(values: dict[str, str], prefix: str, keys: list[str]) -> str:
    return " & ".join(values.get(f"{prefix}/{k}", DASH) for k in keys)


def _tabular(spec: str, header: str, rows: list[str]) -> str:
    body = "\n".join(f"{row} \\\\" for row in rows)
    return (f"\\begin{{tabular}}{{{spec}}}\n\\toprule\n{header} \\\\\n\\midrule\n{body}\n"
            "\\bottomrule\n\\end{tabular}")


def _tables(t: dict[str, pd.DataFrame], values: dict[str, str]) -> dict[str, str]:
    baselines = [
        (f"\\textbf{{{name}}}（完整系統）" if key == "rfs" else name) + " & " + _cells(values, key, TABLE_COLUMNS)
        for name, key in METHODS.items()
    ]
    per_subject = [
        f"{r.subject} & {_int(r.windows)} & {_int(r.events)} & "
        + _cells(values, r.subject, ["sens", "spec", "f1", "evsens", "latmed", "fah"])
        for r in t["per_subject"].sort_values("subject").itertuples()
    ]
    best = _best_threshold(t["sweep_threshold"])["threshold"]
    thresholds = []
    for th in t["sweep_threshold"]["threshold"]:
        mark = ("（主結果）" if np.isclose(th, MAIN_THRESHOLD)
                else "（F1 最高，事後）" if np.isclose(th, best) else "")
        thresholds.append(f"{th:.2f}{mark} & "
                          + _cells(values, threshold_key(th), ["evsens", "latmed", "fah", "sens", "spec", "f1"]))
    smoothing = [
        f"{int(r.smoothing_windows)} & {r.smoothing_s:.1f} & "
        + _cells(values, smoothing_key(r.smoothing_windows), TABLE_COLUMNS)
        for r in t["sweep_smoothing"].itertuples()
    ]
    windows = [f"{r.window_s:g} & " + _cells(values, window_key(r.window_s), TABLE_COLUMNS)
               for r in t["sweep_window"].itertuples()]
    importance = [f"{i} & \\texttt{{{r.feature.replace('_', chr(92) + '_')}}} & {values['imp/' + r.feature]}"
                  for i, r in enumerate(t["feature_importance"].head(10).itertuples(), 1)]
    return {
        "restablebaselines": _tabular("lrrrrrrr", f"方法 & {METRIC_HEADER}", baselines),
        "restablesubjects": _tabular("lrrrrrrrr", "受試者 & 視窗數 & 事件數 & Sens. & Spec. & F1 & 事件偵測率 & "
                                     "延遲中位數 (s) & 誤報／小時", per_subject),
        "restablethreshold": _tabular("lrrrrrr", "門檻 $\\theta$ & 事件偵測率 & 延遲中位數 (s) & 誤報／小時 & "
                                      "Sens. & Spec. & F1", thresholds),
        "restablesmoothing": _tabular("rrrrrrrrr", f"$k$ & 秒 & {METRIC_HEADER}", smoothing),
        "restablewindow": _tabular("rrrrrrrr", f"視窗 (s) & {METRIC_HEADER}", windows),
        "restableimportance": _tabular("rlr", "排名 & 特徵 & 重要度", importance),
    }


def render(results_dir: Path = RESULTS) -> str:
    """The whole paper/generated/results.tex for the given results directory."""
    t = _load(results_dir)
    values = _macros(t)
    lines = [
        "% Generated by python -m experiments.paper_tex from results/. Do not edit by hand.",
        "\\makeatletter",
        "\\newcommand{\\res}[1]{\\ifcsname pstres@#1\\endcsname\\csname pstres@#1\\endcsname"
        "\\else\\PackageError{results}{Unknown result key #1}{See paper/generated/results.tex}\\fi}",
    ]
    lines += [f"\\@namedef{{pstres@{key}}}{{{value}}}" for key, value in values.items()]
    lines.append("\\makeatother")
    for name, table in _tables(t, values).items():
        lines.append(f"\\newcommand{{\\{name}}}{{%\n{table}}}")
    return "\n".join(lines) + "\n"


def _result_values(results_dir: Path) -> np.ndarray:
    values = [pd.read_csv(path).select_dtypes("number").to_numpy(dtype=float).ravel()
              for path in sorted(results_dir.glob("*.csv"))]
    flat = np.concatenate(values)
    return flat[np.isfinite(flat)]


_SKIPPED = re.compile(r"\\res\{[^}]*\}|\\lit\{(?:[^{}]|\{[^{}]*\})*\}")
_DECIMAL = re.compile(r"(?<![\d.])\d+\.\d{2,}(?![\d.])")


def unmatched_decimals(text: str, results_dir: Path = RESULTS) -> list[str]:
    """Hand-typed numbers with >= 2 decimals that no value in results/*.csv rounds to.

    Skipped: \\res{key} (generated) and \\lit{...} (numbers not from results/,
    such as literature quotes and software versions).
    """
    text = _SKIPPED.sub("", text)
    values = _result_values(results_dir)
    unmatched = []
    for number in _DECIMAL.findall(text):
        decimals = len(number.split(".")[1])
        if not np.any(np.isclose(np.round(values, decimals), float(number), rtol=0, atol=1e-9)):
            unmatched.append(number)
    return unmatched


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(render(RESULTS), encoding="utf-8", newline="\n")
    FIGURES.mkdir(parents=True, exist_ok=True)
    for name in RESULT_FIGURES:
        shutil.copyfile(RESULTS / name, FIGURES / name)
    print(f"Wrote {OUTPUT.relative_to(ROOT)} and {len(RESULT_FIGURES)} figures to {FIGURES.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
