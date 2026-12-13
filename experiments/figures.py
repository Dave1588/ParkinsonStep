"""PNG figures for the paper and slides (static, light background)."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

# Reference categorical palette (light mode), assigned in fixed order.
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]
TEXT, TEXT_2, GRID = "#191919", "#666666", "#e3e3e3"
BLUES = LinearSegmentedColormap.from_list("blues", ["#f4f8fd", "#257de0", "#0d3f7a"])

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": TEXT_2, "axes.labelcolor": TEXT, "axes.titlecolor": TEXT,
    "xtick.color": TEXT_2, "ytick.color": TEXT_2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "figure.dpi": 150, "savefig.bbox": "tight", "lines.linewidth": 2,
})


def _save(fig, path: Path) -> None:
    fig.savefig(path)
    plt.close(fig)


def baselines(table: pd.DataFrame, n_subjects: int, path: Path) -> None:
    panels = [("sensitivity", "Sensitivity"), ("specificity", "Specificity"), ("f1", "F1"),
              ("latency_median_s", "Median latency (s)"), ("false_alarms_per_hour", "False alarms / hour")]
    fig, axes = plt.subplots(1, len(panels), figsize=(15, 3.8))
    methods = table["method"].tolist()
    x = np.arange(len(methods))
    for ax, (col, title) in zip(axes, panels):
        values = table[col].to_numpy(dtype=float)
        ax.bar(x, values, width=0.7, color=SERIES[: len(methods)], edgecolor="white", linewidth=2)
        for xi, v in zip(x, values):
            ax.annotate(f"{v:.2f}" if v < 10 else f"{v:.0f}", (xi, v), xytext=(0, 3),
                        textcoords="offset points", ha="center", va="bottom", fontsize=8, color=TEXT)
        ax.set_title(title)
        ax.set_xticks(x, methods, rotation=30, ha="right")
        ax.grid(axis="x", visible=False)
        ax.margins(y=0.15)
        if col in ("sensitivity", "specificity", "f1"):
            ax.set_ylim(0, 1.1)
    fig.suptitle(f"Four baselines, Leave-One-Subject-Out (pooled over {n_subjects} subjects)", color=TEXT)
    fig.tight_layout()
    _save(fig, path)


def confusion_matrices(table: pd.DataFrame, path: Path) -> None:
    fig, axes = plt.subplots(1, len(table), figsize=(3.3 * len(table), 3.4))
    for ax, row in zip(np.atleast_1d(axes), table.itertuples()):
        counts = np.array([[row.tn, row.fp], [row.fn, row.tp]], dtype=float)
        share = counts / counts.sum(axis=1, keepdims=True)
        ax.imshow(share, cmap=BLUES, vmin=0, vmax=1)
        for (i, j), n in np.ndenumerate(counts):
            ax.text(j, i, f"{int(n):,}\n{share[i, j]:.1%}", ha="center", va="center", fontsize=9,
                    color="white" if share[i, j] > 0.55 else TEXT)
        ax.set_xticks([0, 1], ["No FoG", "FoG"])
        ax.set_yticks([0, 1], ["No FoG", "FoG"])
        ax.set_xlabel("Predicted")
        ax.set_ylabel("Actual")
        ax.set_title(row.method)
        ax.grid(False)
        for spine in ax.spines.values():
            spine.set_visible(False)
    fig.suptitle("Window-level confusion matrices (row-normalised shading)", color=TEXT)
    fig.tight_layout()
    _save(fig, path)


def feature_importance(importance: pd.Series, path: Path, top: int = 15) -> None:
    top_features = importance.head(top)[::-1]
    fig, ax = plt.subplots(figsize=(6.5, 5))
    ax.barh(top_features.index, top_features.to_numpy(), height=0.7, color=SERIES[0])
    ax.set_xlabel("Mean decrease in impurity")
    ax.set_title(f"Random Forest feature importance (top {top}, final model)")
    ax.grid(axis="y", visible=False)
    _save(fig, path)


def sweep(table: pd.DataFrame, x: str, xlabel: str, default: float, path: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(14, 3.8))
    xs = table[x].to_numpy(dtype=float)

    ax = axes[0]
    for color, (col, name) in zip(SERIES, [("sensitivity", "Sensitivity"), ("specificity", "Specificity"),
                                           ("f1", "F1")]):
        ys = table[col].to_numpy(dtype=float)
        ax.plot(xs, ys, color=color, marker="o", markersize=5, label=name)
    ax.set_ylim(0, 1.05)
    ax.set_title("Window-level rates")
    ax.legend(frameon=False, loc="lower left")

    for ax, col, title in [(axes[1], "latency_median_s", "Median detection latency (s)"),
                           (axes[2], "false_alarms_per_hour", "False alarms / hour")]:
        ax.plot(xs, table[col].to_numpy(dtype=float), color=SERIES[0], marker="o", markersize=5)
        ax.set_title(title)
        ax.set_ylim(bottom=0)

    for ax in axes:
        ax.axvline(default, color=TEXT_2, linestyle="--", linewidth=1)
        ax.set_xlabel(xlabel)
    axes[0].annotate("default", (default, 1.0), xytext=(4, 0), textcoords="offset points",
                     color=TEXT_2, fontsize=8)
    fig.tight_layout()
    _save(fig, path)
