"""Window- and event-level evaluation of FoG alarms (protocol: docs/adr/0002-evaluation-protocol.md)."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.daphnet import IDENTITY
from src.features import segments

_COUNTS = ["windows", "tp", "fp", "tn", "fn", "events", "detected_events", "false_alarms", "hours"]


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """Half-open [start, stop) index ranges of consecutive True values."""
    edges = np.diff(np.r_[0, mask.astype(np.int8), 0])
    return list(zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)))


def _ratio(num, den) -> float:
    return float(num) / den if den else float("nan")


def _rates(counts: pd.Series, latencies: np.ndarray) -> dict:
    precision = _ratio(counts["tp"], counts["tp"] + counts["fp"])
    sensitivity = _ratio(counts["tp"], counts["tp"] + counts["fn"])
    return {
        "sensitivity": sensitivity,
        "specificity": _ratio(counts["tn"], counts["tn"] + counts["fp"]),
        "precision": precision,
        # Undefined (not 0) when there is no FoG to find, like sensitivity.
        "f1": _ratio(2 * counts["tp"], 2 * counts["tp"] + counts["fp"] + counts["fn"])
        if counts["tp"] + counts["fn"] else float("nan"),
        "event_sensitivity": _ratio(counts["detected_events"], counts["events"]),
        "latency_mean_s": float(np.mean(latencies)) if len(latencies) else float("nan"),
        "latency_median_s": float(np.median(latencies)) if len(latencies) else float("nan"),
        "false_alarms_per_hour": _ratio(counts["false_alarms"], counts["hours"]),
    }


@dataclass
class Evaluation:
    events: pd.DataFrame  # one row per FoG event: subject, onset_s, detected, latency_s
    subjects: pd.DataFrame  # one row per subject (index): counts and rates

    def summary(self) -> dict:
        """Rates pooled over all subjects.

        Subjects without FoG have no TP/FN, so they leave sensitivity untouched;
        their false-positive windows still count in specificity, precision/F1
        and false alarms.
        """
        counts = self.subjects[_COUNTS].sum()
        latencies = self.events["latency_s"].dropna().to_numpy()
        return {**counts.to_dict(), **_rates(counts, latencies)}


def evaluate(windows: pd.DataFrame, alarms, *, window_s: float) -> Evaluation:
    """Score 0/1 `alarms` (aligned with the rows of `windows`) against the FoG annotations.

    `windows` needs the identity columns, t_start_s, fog_fraction and label
    (as made by `features.extract_windows`); row order does not matter.
    """
    table = windows[[*IDENTITY, "t_start_s", "fog_fraction", "label"]].assign(
        alarm=np.asarray(alarms, dtype=bool))

    events, per_subject = [], {}
    for (subject, *_), seg in segments(table):
        t = seg["t_start_s"].to_numpy()
        fog = seg["fog_fraction"].to_numpy()
        label = seg["label"].to_numpy().astype(bool)
        alarm = seg["alarm"].to_numpy()
        counts = per_subject.setdefault(subject, dict.fromkeys(_COUNTS, 0))

        counts["windows"] += len(seg)
        counts["tp"] += int((alarm & label).sum())
        counts["fp"] += int((alarm & ~label).sum())
        counts["tn"] += int((~alarm & ~label).sum())
        counts["fn"] += int((~alarm & label).sum())
        counts["hours"] += (t[-1] - t[0] + window_s) / 3600.0

        for start, stop in _runs(fog > 0):
            if not label[start:stop].any():
                continue  # freezing too brief to label any window: neither an event nor a false alarm
            onset = t[start] + window_s * (1.0 - fog[start])
            hits = np.flatnonzero(alarm[start:stop])
            latency = t[start + hits[0]] + window_s - onset if len(hits) else float("nan")
            events.append({"subject": subject, "onset_s": onset, "detected": len(hits) > 0, "latency_s": latency})
            counts["events"] += 1
            counts["detected_events"] += int(len(hits) > 0)

        counts["false_alarms"] += sum(1 for start, stop in _runs(alarm) if not (fog[start:stop] > 0).any())

    events = pd.DataFrame(events, columns=["subject", "onset_s", "detected", "latency_s"])
    rows = {}
    for subject, counts in per_subject.items():
        latencies = events.loc[events["subject"] == subject, "latency_s"].dropna().to_numpy()
        rows[subject] = {**counts, **_rates(pd.Series(counts), latencies)}
    subjects = pd.DataFrame.from_dict(rows, orient="index").rename_axis("subject")
    return Evaluation(events=events, subjects=subjects)


def loso_probabilities(windows: pd.DataFrame, make_model: Callable[[], object], features: list[str]) -> np.ndarray:
    """Leave-One-Subject-Out FoG probability for every window (aligned with the rows of `windows`).

    For each subject a fresh `make_model()` is fitted on all other subjects'
    windows and scores only that subject's windows.
    """
    probabilities = np.full(len(windows), np.nan)
    subjects = windows["subject"].to_numpy()
    X, y = windows[features], windows["label"].to_numpy()
    for subject in np.unique(subjects):
        test = subjects == subject
        model = make_model().fit(X[~test], y[~test])
        probabilities[test] = model.predict_proba(X[test])[:, 1]
    return probabilities
