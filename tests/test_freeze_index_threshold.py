"""Freeze Index threshold baseline (Moore et al., 2008; power gate from Bächlin et al., 2010).

A window is FoG when its Freeze Index is above a threshold and the leg is
actually moving (total 0.5-8 Hz power above a threshold). Both thresholds are
learned from the training windows only.
"""

import numpy as np
import pandas as pd

from src.detection import FreezeIndexThreshold


def windows(fi, power):
    return pd.DataFrame({"freeze_index_vert": fi, "power_total_vert": power})


def training_set():
    rng = np.random.default_rng(0)
    walking = windows(rng.uniform(0.1, 1.0, 200), rng.uniform(1e4, 1e5, 200))
    freezing = windows(rng.uniform(3.0, 10.0, 50), rng.uniform(1e4, 1e5, 50))
    standing = windows(rng.uniform(3.0, 10.0, 100), rng.uniform(1.0, 50.0, 100))  # high FI, no movement
    X = pd.concat([walking, freezing, standing], ignore_index=True)
    y = np.r_[np.zeros(200), np.ones(50), np.zeros(100)].astype(int)
    return X, y


def test_flags_trembling_and_passes_walking():
    model = FreezeIndexThreshold().fit(*training_set())
    unseen = windows([0.5, 6.0], [5e4, 5e4])
    assert model.predict(unseen).tolist() == [0, 1]


def test_standing_still_is_not_freezing_despite_high_freeze_index():
    model = FreezeIndexThreshold().fit(*training_set())
    assert model.predict(windows([8.0], [10.0])).tolist() == [0]


def test_threshold_moves_with_the_training_data():
    X, y = training_set()
    shifted = X.assign(freeze_index_vert=X["freeze_index_vert"] * 10)
    unseen = windows([6.0], [5e4])  # FoG-like for the original data, walking-like after the shift
    assert FreezeIndexThreshold().fit(X, y).predict(unseen).tolist() == [1]
    assert FreezeIndexThreshold().fit(shifted, y).predict(unseen).tolist() == [0]


def test_probabilities_are_hard_decisions_in_sklearn_layout():
    model = FreezeIndexThreshold().fit(*training_set())
    proba = model.predict_proba(windows([0.5, 6.0], [5e4, 5e4]))
    assert proba.tolist() == [[1.0, 0.0], [0.0, 1.0]]
