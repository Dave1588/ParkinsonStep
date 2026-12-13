"""Leave-One-Subject-Out: every subject is scored by a model that never saw it."""

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin

from src.detection import make_detector
from src.evaluation import loso_probabilities

SUBJECTS = ["S01", "S02", "S03", "S04"]


def feature_table(n_per_subject=40, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for code, subject in enumerate(SUBJECTS):
        label = (rng.random(n_per_subject) < 0.3).astype(int)
        rows.append(pd.DataFrame({
            "subject": subject, "subject_code": float(code),
            "x1": rng.normal(label * 2.0, 1.0), "x2": rng.normal(0.0, 1.0, n_per_subject),
            "label": label,
        }))
    return pd.concat(rows, ignore_index=True)


class FlagsSubjectsItWasTrainedOn(ClassifierMixin, BaseEstimator):
    def fit(self, X, y):
        self.seen_ = set(X["subject_code"])
        self.classes_ = np.array([0, 1])
        return self

    def predict_proba(self, X):
        p = X["subject_code"].isin(self.seen_).to_numpy(dtype=float)
        return np.column_stack([1 - p, p])


def test_no_subject_is_scored_by_a_model_trained_on_it():
    table = feature_table()
    probs = loso_probabilities(table, FlagsSubjectsItWasTrainedOn, ["subject_code", "x1"])
    assert len(probs) == len(table)
    assert (probs == 0).all()


def test_random_forest_results_are_reproducible_with_a_fixed_seed():
    table = feature_table()
    def run():
        return loso_probabilities(table, lambda: make_detector("random_forest", seed=7), ["x1", "x2"])
    assert np.array_equal(run(), run())


def test_every_detector_scores_every_window_with_a_probability():
    table = feature_table().rename(columns={"x1": "freeze_index_vert", "x2": "power_total_vert"})
    table["power_total_vert"] = table["power_total_vert"].abs()
    features = ["freeze_index_vert", "power_total_vert"]
    for name in ["freeze_index", "logistic_regression", "random_forest"]:
        probs = loso_probabilities(table, lambda: make_detector(name, seed=0), features)
        assert probs.shape == (len(table),)
        assert ((probs >= 0) & (probs <= 1)).all()
