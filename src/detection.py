"""FoG detectors and the causal smoothing that turns window probabilities into alarms."""

from collections import deque

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from src.daphnet import IDENTITY

DETECTORS = ["freeze_index", "logistic_regression", "random_forest"]


class FreezeIndexThreshold(ClassifierMixin, BaseEstimator):
    """Freeze Index rule (Moore et al., 2008) with a movement gate (Bächlin et al., 2010).

    FoG when `fi_feature > fi_threshold_` and `power_feature > power_threshold_`.
    `fit` grid-searches both thresholds over training quantiles for the best
    window-level F1, so nothing is tuned on the held-out subject.
    """

    def __init__(self, fi_feature: str = "freeze_index_vert", power_feature: str = "power_total_vert"):
        self.fi_feature = fi_feature
        self.power_feature = power_feature

    def fit(self, X: pd.DataFrame, y):
        fi = X[self.fi_feature].to_numpy(dtype=float)
        power = X[self.power_feature].to_numpy(dtype=float)
        y = np.asarray(y, dtype=bool)
        fi_grid = np.unique(np.percentile(fi, np.arange(1, 100)))
        power_grid = np.unique(np.percentile(power, np.arange(0, 55, 5)))

        above_fi = fi[None, :] > fi_grid[:, None]  # (n_fi, n_windows)
        best = (-1.0, fi_grid[0], power_grid[0])
        for power_threshold in power_grid:
            flagged = above_fi & (power > power_threshold)[None, :]
            tp = (flagged & y).sum(axis=1)
            f1 = 2 * tp / (flagged.sum(axis=1) + y.sum()).clip(min=1)
            i = int(np.argmax(f1))
            if f1[i] > best[0]:
                best = (f1[i], fi_grid[i], power_threshold)
        _, self.fi_threshold_, self.power_threshold_ = best
        self.classes_ = np.array([0, 1])
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return ((X[self.fi_feature].to_numpy(dtype=float) > self.fi_threshold_)
                & (X[self.power_feature].to_numpy(dtype=float) > self.power_threshold_)).astype(int)

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        p = self.predict(X).astype(float)
        return np.column_stack([1.0 - p, p])


def _check_k(k: int) -> int:
    if k < 1:
        raise ValueError(f"smoothing length k must be >= 1, got {k}")
    return int(k)


class StreamingSmoother:
    """Average of the last `k` probabilities, fed one window at a time (fewer at the start)."""

    def __init__(self, k: int):
        self._recent = deque(maxlen=_check_k(k))

    def update(self, probability: float) -> float:
        self._recent.append(float(probability))
        return sum(self._recent) / len(self._recent)

    def reset(self) -> None:
        self._recent.clear()


def smooth(probabilities, k: int) -> np.ndarray:
    """Causal moving average of one contiguous stream; same result as `StreamingSmoother`."""
    k = _check_k(k)
    p = np.asarray(probabilities, dtype=float)
    cumulative = np.concatenate([[0.0], np.cumsum(p)])
    end = np.arange(1, len(p) + 1)
    start = np.maximum(end - k, 0)
    return (cumulative[end] - cumulative[start]) / (end - start)


def _signed_log(x):
    # Band powers span ~6 orders of magnitude; compress them so a linear model can use them.
    x = np.asarray(x, dtype=float)
    return np.sign(x) * np.log1p(np.abs(x))


class _ReproducibleForest(RandomForestClassifier):
    """Fits trees in parallel but predicts single-threaded.

    Parallel prediction sums tree votes in thread-completion order, so reruns
    can differ in the last bit and flip windows sitting exactly at a threshold.
    """

    def predict_proba(self, X):
        n_jobs, self.n_jobs = self.n_jobs, 1
        try:
            return super().predict_proba(X)
        finally:
            self.n_jobs = n_jobs


def make_detector(name: str, *, seed: int = 0):
    """An unfitted window classifier with `fit(X, y)` and `predict_proba(X)`; X is a feature DataFrame."""
    if name == "freeze_index":
        return FreezeIndexThreshold()
    if name == "logistic_regression":
        return make_pipeline(FunctionTransformer(_signed_log), StandardScaler(),
                             LogisticRegression(class_weight="balanced", max_iter=2000, random_state=seed))
    if name == "random_forest":
        return _ReproducibleForest(n_estimators=200, min_samples_leaf=5, class_weight="balanced_subsample",
                                  n_jobs=-1, random_state=seed)
    raise ValueError(f"unknown detector {name!r}; choose from {DETECTORS}")


def alarms_from_probabilities(windows: pd.DataFrame, probabilities, *, threshold: float = 0.5,
                              smoothing: int = 1) -> np.ndarray:
    """0/1 alarm per window: causal `smoothing`-window average of the probabilities >= `threshold`.

    Smoothing restarts at every contiguous segment, as the live stream does
    when it starts. Output is aligned with the rows of `windows`.
    """
    probabilities = np.asarray(probabilities, dtype=float)
    order = windows.reset_index(drop=True).sort_values([*IDENTITY, "t_start_s"], kind="stable")
    smoothed = np.empty_like(probabilities)
    for _, seg in order.groupby(IDENTITY, sort=False):
        rows = seg.index.to_numpy()
        smoothed[rows] = smooth(probabilities[rows], smoothing)
    return (smoothed >= threshold).astype(int)
