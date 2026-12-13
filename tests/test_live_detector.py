"""The live insole detector must agree with the offline experiments.

The streaming side sees one sample at a time; the experiments see whole
recordings. Given the same samples and the same model, both must compute the
same features, the same smoothed alarms, and the live side must turn the start
of each alarm into exactly one cue.
"""

import numpy as np
import pandas as pd
import pytest

from src.daphnet import ANKLE_AXES, FS
from src.detection import alarms_from_probabilities
from src.features import FEATURE_COLUMNS, extract_windows, window_features
from src.stream.insole import samples_from_recording
from src.stream.live import LiveDetector


def recording(n_samples, *, subject="S01", run=1, segment=1, seed=0, t0_ms=0):
    rng = np.random.default_rng(seed)
    t = np.arange(n_samples)
    return pd.DataFrame({
        "subject": subject,
        "run": run,
        "segment": segment,
        "time_ms": t0_ms + t * 1000 // FS,
        "ankle_fwd": np.sin(2 * np.pi * 1.5 * t / FS) * 300 + rng.normal(0, 50, n_samples),
        "ankle_vert": np.sin(2 * np.pi * 5.0 * t / FS) * 200 + 1000 + rng.normal(0, 50, n_samples),
        "ankle_lat": rng.normal(0, 80, n_samples),
        "fog": np.zeros(n_samples, bool),
    })


def test_features_of_one_window_match_the_offline_window_table():
    rec = recording(5 * FS)
    offline = extract_windows(rec, FS, window_s=2.0, step_s=0.5)
    size, step = 2 * FS, FS // 2
    for i, row in offline.iterrows():
        samples = rec[ANKLE_AXES].to_numpy()[i * step: i * step + size]
        live = window_features(samples, FS)
        assert list(live) == FEATURE_COLUMNS
        assert [live[c] for c in FEATURE_COLUMNS] == pytest.approx(row[FEATURE_COLUMNS].tolist(), rel=1e-9)


class FreezeIndexProbability:
    """Stand-in model: probability rises with the vertical Freeze Index."""

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        fi = X["freeze_index_vert"].to_numpy(dtype=float)
        p = fi / (1.0 + fi)
        return np.column_stack([1.0 - p, p])


def alternating_gait(n_samples, *, segment=1, run=1, period_s=3.0, seed=0):
    """Walking (1.5 Hz) and trembling (5 Hz) take turns every `period_s`, so alarms toggle."""
    rec = recording(n_samples, segment=segment, run=run, seed=seed)
    t = np.arange(n_samples) / FS
    trembling = (t // period_s) % 2 == 1
    freq = np.where(trembling, 5.0, 1.5)
    rec["ankle_vert"] = 300 * np.sin(2 * np.pi * freq * t) + np.random.default_rng(seed).normal(0, 30, n_samples)
    rec["fog"] = trembling
    return rec


def live_decisions(rec, *, threshold=0.5, smoothing=4):
    detector = LiveDetector(FreezeIndexProbability(), FEATURE_COLUMNS, fs=FS, window_s=2.0, step_s=0.5,
                            threshold=threshold, smoothing=smoothing)
    decisions = []
    for sample in samples_from_recording(rec):
        decision = detector.push(sample)
        if decision is not None:
            decisions.append(decision)
    return decisions


def test_live_alarms_match_offline_alarms_across_segments():
    rec = pd.concat([alternating_gait(20 * FS, segment=1), alternating_gait(15 * FS, segment=2, seed=1)],
                    ignore_index=True)
    offline = extract_windows(rec, FS, window_s=2.0, step_s=0.5)
    probabilities = FreezeIndexProbability().predict_proba(offline[FEATURE_COLUMNS])[:, 1]
    expected = alarms_from_probabilities(offline, probabilities, threshold=0.5, smoothing=4)

    decisions = live_decisions(rec)

    assert len(decisions) == len(offline)
    assert [d.alarm for d in decisions] == expected.astype(bool).tolist()
    assert [d.probability for d in decisions] == pytest.approx(probabilities)
    assert 0 < expected.sum() < len(expected)  # the data really toggles


def test_decision_is_stamped_with_the_window_end_and_its_true_freezing_fraction():
    rec = alternating_gait(4 * FS)
    decisions = live_decisions(rec)
    offline = extract_windows(rec, FS, window_s=2.0, step_s=0.5)
    assert [d.t_end_s for d in decisions] == pytest.approx((offline["t_start_s"] + 2.0).tolist(), abs=1 / FS)
    assert [d.fog_fraction for d in decisions] == pytest.approx(offline["fog_fraction"].tolist())


def test_a_cue_fires_once_when_an_alarm_starts_and_not_again_while_it_lasts():
    rec = pd.concat([alternating_gait(20 * FS, segment=1), alternating_gait(15 * FS, segment=2, seed=1)],
                    ignore_index=True)
    decisions = live_decisions(rec)
    previous = {}
    for d in decisions:
        was_on = previous.get(d.segment, False)
        assert d.cue == (d.alarm and not was_on)
        previous[d.segment] = d.alarm
    assert sum(d.cue for d in decisions) >= 2


def test_smoothing_restarts_when_a_new_segment_begins():
    # Segment 1 ends trembling (alarm on); segment 2 starts with calm walking.
    # Carrying the smoother over would keep the alarm on into segment 2.
    trembling_end = alternating_gait(6 * FS, period_s=3.0)
    calm = recording(3 * FS, segment=2)
    calm["ankle_vert"] = 300 * np.sin(2 * np.pi * 1.5 * np.arange(3 * FS) / FS)
    decisions = live_decisions(pd.concat([trembling_end, calm], ignore_index=True), smoothing=8)
    first_of_segment_2 = next(d for d in decisions if d.segment == 2)
    assert decisions[decisions.index(first_of_segment_2) - 1].alarm
    assert not first_of_segment_2.alarm
