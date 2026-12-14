"""LaTeX numbers and tables for the paper, generated from results/.

Usage:  python -m experiments.paper_tex

Writes paper/generated/results.tex and copies the result figures to paper/figures/. The paper prints every experimental number
through \\res{key} (e.g. \\res{rfs/f1}) or the generated tables, so the paper
cannot drift from results/ (tests/test_paper_tex.py checks the file is current).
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

METHODS = {"FI threshold": "fi", "Logistic Regression": "lr", "Random Forest": "rf", "RF + smoothing": "rfs"}
METRICS = {  # column -> (key, decimals)
    "sensitivity": ("sens", 3), "specificity": ("spec", 3), "precision": ("prec", 3), "f1": ("f1", 3),
    "event_sensitivity": ("evsens", 3), "latency_median_s": ("latmed", 3), "latency_mean_s": ("latmean", 3),
    "false_alarms_per_hour": ("fah", 1),
}
COUNTS = {"events": "events", "detected_events": "detected", "false_alarms": "fa", "fp": "fpwin"}


def _int(value: float) -> str:
    return f"{int(round(value)):,}".replace(",", "{,}")


def _row_macros(prefix: str, row: pd.Series) -> dict[str, str]:
    out = {}
    for col, (key, decimals) in METRICS.items():
        if pd.notna(row[col]):
            out[f"{prefix}/{key}"] = f"{row[col]:.{decimals}f}"
    for col, key in COUNTS.items():
        out[f"{prefix}/{key}"] = _int(row[col])
    return out


def _read(results_dir: Path, name: str) -> pd.DataFrame:
    return pd.read_csv(results_dir / f"{name}.csv")


def macros(results_dir: Path = RESULTS) -> dict[str, str]:
    """Every experimental number of the paper, keyed as used in \\res{key}."""
    out: dict[str, str] = {}
    baselines = _read(results_dir, "baselines")
    for _, row in baselines.iterrows():
        out.update(_row_macros(METHODS[row["method"]], row))

    main = baselines.set_index("method").loc["RF + smoothing"]
    per_subject = _read(results_dir, "per_subject")
    out.update({
        "data/windows": _int(main["windows"]),
        "data/fogwindows": _int(main["tp"] + main["fn"]),
        "data/fogpct": f"{100 * (main['tp'] + main['fn']) / main['windows']:.1f}",
        "data/events": _int(main["events"]),
        "data/hours": f"{main['hours']:.2f}",
        "data/subjects": _int(per_subject["subject"].nunique()),
    })

    for _, row in per_subject[per_subject["method"] == "RF + smoothing"].iterrows():
        out.update(_row_macros(row["subject"], row))
    for _, row in _read(results_dir, "sweep_window").iterrows():
        out.update(_row_macros(f"win{row['window_s']:g}", row))
    for _, row in _read(results_dir, "sweep_smoothing").iterrows():
        out.update(_row_macros(f"sm{int(row['smoothing_windows'])}", row))
    for _, row in _read(results_dir, "sweep_threshold").iterrows():
        out.update(_row_macros(f"thr{row['threshold']:.2f}".rstrip("0"), row))
    for _, row in _read(results_dir, "feature_importance").iterrows():
        out[f"imp/{row['feature']}"] = f"{row['importance']:.3f}"
    return out


TABLE_COLUMNS = ["sens", "spec", "prec", "f1", "evsens", "latmed", "fah"]
DASH = "---"


def _cells(m: dict[str, str], prefix: str, keys: list[str]) -> str:
    return " & ".join(m.get(f"{prefix}/{k}", DASH) for k in keys)


def _tabular(spec: str, header: str, rows: list[str]) -> str:
    body = "\n".join(f"{row} \\\\" for row in rows)
    return (f"\\begin{{tabular}}{{{spec}}}\n\\toprule\n{header} \\\\\n\\midrule\n{body}\n"
            "\\bottomrule\n\\end{tabular}")


def _tables(results_dir: Path, m: dict[str, str]) -> dict[str, str]:
    metric_header = ("Sens. & Spec. & Prec. & F1 & 事件偵測率 & 延遲中位數 (s) & 誤報／小時")
    baselines = [
        (f"\\textbf{{{name}}}（完整系統）" if key == "rfs" else name) + " & " + _cells(m, key, TABLE_COLUMNS)
        for name, key in METHODS.items()
    ]
    subjects = sorted(_read(results_dir, "per_subject")["subject"].unique())
    per_subject = []
    for s in subjects:
        row = _read(results_dir, "per_subject").query("subject == @s and method == 'RF + smoothing'").iloc[0]
        per_subject.append(f"{s} & {_int(row['windows'])} & {m[f'{s}/events']} & "
                           + _cells(m, s, ["sens", "spec", "f1", "evsens", "latmed", "fah"]))
    thresholds = []
    for t in _read(results_dir, "sweep_threshold")["threshold"]:
        key = f"thr{t:.2f}".rstrip("0")
        mark = "（主結果）" if key == "thr0.5" else "（F1 最高，事後）" if key == "thr0.35" else ""
        thresholds.append(f"{t:.2f}{mark} & " + _cells(m, key, ["evsens", "latmed", "fah", "sens", "spec", "f1"]))
    smoothing = [
        f"{int(r.smoothing_windows)} & {r.smoothing_s:.1f} & " + _cells(m, f"sm{int(r.smoothing_windows)}", TABLE_COLUMNS)
        for r in _read(results_dir, "sweep_smoothing").itertuples()
    ]
    windows = [f"{r.window_s:.0f} & " + _cells(m, f"win{r.window_s:g}", TABLE_COLUMNS)
               for r in _read(results_dir, "sweep_window").itertuples()]
    importance = [f"{i} & \\texttt{{{r.feature.replace('_', chr(92) + '_')}}} & {m['imp/' + r.feature]}"
                  for i, r in enumerate(_read(results_dir, "feature_importance").head(10).itertuples(), 1)]
    return {
        "restablebaselines": _tabular("lrrrrrrr", f"方法 & {metric_header}", baselines),
        "restablesubjects": _tabular("lrrrrrrrr", "受試者 & 視窗數 & 事件數 & Sens. & Spec. & F1 & 事件偵測率 & "
                                     "延遲中位數 (s) & 誤報／小時", per_subject),
        "restablethreshold": _tabular("lrrrrrr", "門檻 $\\theta$ & 事件偵測率 & 延遲中位數 (s) & 誤報／小時 & "
                                      "Sens. & Spec. & F1", thresholds),
        "restablesmoothing": _tabular("rrrrrrrrr", f"$k$ & 秒 & {metric_header}", smoothing),
        "restablewindow": _tabular("rrrrrrrr", f"視窗 (s) & {metric_header}", windows),
        "restableimportance": _tabular("rlr", "排名 & 特徵 & 重要度", importance),
    }


def render(results_dir: Path = RESULTS) -> str:
    """The whole paper/generated/results.tex for the given results directory."""
    m = macros(results_dir)
    lines = [
        "% Generated by python -m experiments.paper_tex from results/. Do not edit by hand.",
        "\\makeatletter",
        "\\newcommand{\\res}[1]{\\ifcsname pstres@#1\\endcsname\\csname pstres@#1\\endcsname"
        "\\else\\PackageError{results}{Unknown result key #1}{See paper/generated/results.tex}\\fi}",
    ]
    lines += [f"\\@namedef{{pstres@{key}}}{{{value}}}" for key, value in m.items()]
    lines.append("\\makeatother")
    for name, table in _tables(results_dir, m).items():
        lines.append(f"\\newcommand{{\\{name}}}{{%\n{table}}}")
    return "\n".join(lines) + "\n"


def _result_values(results_dir: Path) -> np.ndarray:
    values = [pd.read_csv(path).select_dtypes("number").to_numpy(dtype=float).ravel()
              for path in sorted(results_dir.glob("*.csv"))]
    flat = np.concatenate(values)
    return flat[np.isfinite(flat)]


def unmatched_decimals(text: str, results_dir: Path = RESULTS) -> list[str]:
    """Hand-typed numbers with >= 2 decimals that no value in results/*.csv rounds to.

    Numbers quoted from the literature are written \\lit{...} in the paper and skipped.
    """
    text = re.sub(r"\\lit\{[^}]*\}", "", text)
    values = _result_values(results_dir)
    unmatched = []
    for number in re.findall(r"(?<![\d.])\d+\.\d{2,}(?![\d.])", text):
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
