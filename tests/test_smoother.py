"""Causal moving-average smoothing of FoG probabilities.

The experiments smooth a whole recording at once; the live insole (ticket 04)
smooths one window at a time. Both must give the same alarms, and neither may
look at future windows.
"""

import numpy as np
import pandas as pd
import pytest

from src.detection import StreamingSmoother, alarms_from_probabilities, smooth


def test_each_output_averages_the_current_and_previous_k_minus_1_windows():
    out = smooth([0.0, 1.0, 1.0, 0.0, 1.0], k=3)
    assert out == pytest.approx([0.0, 0.5, 2 / 3, 2 / 3, 2 / 3])


def test_k_of_one_leaves_probabilities_unchanged():
    probs = [0.1, 0.9, 0.4]
    assert smooth(probs, k=1) == pytest.approx(probs)


def test_output_does_not_depend_on_future_windows():
    rng = np.random.default_rng(0)
    probs = rng.random(20)
    altered_future = probs.copy()
    altered_future[10:] = 1.0 - altered_future[10:]
    assert smooth(altered_future, k=4)[:10] == pytest.approx(smooth(probs, k=4)[:10])


def test_streaming_smoother_matches_batch_smoothing():
    probs = np.random.default_rng(1).random(30)
    smoother = StreamingSmoother(k=5)
    assert [smoother.update(p) for p in probs] == pytest.approx(smooth(probs, k=5))


def test_streaming_smoother_forgets_history_after_reset():
    smoother = StreamingSmoother(k=3)
    for p in [1.0, 1.0, 1.0]:
        smoother.update(p)
    smoother.reset()
    assert smoother.update(0.0) == 0.0


def test_k_must_be_positive():
    with pytest.raises(ValueError):
        smooth([0.5], k=0)


def test_alarms_restart_smoothing_at_each_segment():
    windows = pd.DataFrame({"subject": "S01", "run": 1, "segment": [1, 1, 1, 2, 2],
                            "t_start_s": [0.0, 0.5, 1.0, 50.0, 50.5]})
    probs = [1.0, 1.0, 1.0, 0.0, 1.0]
    # Without the restart, segment 2's first window would average in segment 1's ones.
    alarms = alarms_from_probabilities(windows, probs, threshold=0.5, smoothing=2)
    assert alarms.tolist() == [1, 1, 1, 0, 1]
