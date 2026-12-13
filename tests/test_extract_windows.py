"""Sliding 2-second windows over a recording, labelled by majority vote."""

import numpy as np
import pandas as pd

from src.daphnet import FS, IDENTITY
from src.features import extract_windows


def recording(n_samples, *, subject="S01", run=1, segment=1, fog=None, vert=None, t0_ms=0):
    t = np.arange(n_samples)
    return pd.DataFrame({
        "subject": subject,
        "run": run,
        "segment": segment,
        "time_ms": t0_ms + t * 1000 // FS,
        "ankle_fwd": np.sin(2 * np.pi * 1.5 * t / FS),
        "ankle_vert": np.sin(2 * np.pi * 1.5 * t / FS) if vert is None else vert,
        "ankle_lat": 0.1 * np.cos(2 * np.pi * 1.5 * t / FS),
        "fog": np.zeros(n_samples, bool) if fog is None else fog,
    })


def test_step_controls_how_many_windows_fit():
    # 3 s of samples, 2 s windows every 0.5 s: starts at 0, 0.5, 1.0 s.
    assert len(extract_windows(recording(3 * FS), FS, window_s=2, step_s=0.5)) == 3
    # every 1 s: starts at 0, 1.0 s.
    assert len(extract_windows(recording(3 * FS), FS, window_s=2, step_s=1.0)) == 2


def test_windows_never_span_a_segment_or_run_boundary():
    # Each 2.5 s piece fits 2 windows on its own; joined (5 s) it would fit 7.
    pieces = pd.concat([
        recording(160, segment=1),
        recording(160, segment=2, t0_ms=5000),
        recording(160, run=2, segment=1),
        recording(160, subject="S02", segment=1),
    ])
    windows = extract_windows(pieces, FS, window_s=2, step_s=0.5)
    assert len(windows) == 8
    assert windows.groupby(IDENTITY).size().tolist() == [2, 2, 2, 2]


def test_window_is_fog_when_at_least_half_its_samples_are_freezing():
    half = np.r_[np.zeros(64, bool), np.ones(64, bool)]  # 64 of 128 freezing
    just_under = np.r_[np.zeros(65, bool), np.ones(63, bool)]  # 63 of 128
    fog_win = extract_windows(recording(128, fog=half), FS, window_s=2, step_s=0.5)
    walk_win = extract_windows(recording(128, fog=just_under), FS, window_s=2, step_s=0.5)
    assert fog_win["fog_fraction"].item() == 0.5 and fog_win["label"].item() == 1
    assert walk_win["fog_fraction"].item() == 63 / 128 and walk_win["label"].item() == 0


def test_window_carries_identity_and_start_time():
    windows = extract_windows(recording(3 * FS, subject="S05", run=2, t0_ms=10_000), FS, window_s=2, step_s=0.5)
    assert windows["subject"].tolist() == ["S05"] * 3
    assert windows["run"].tolist() == [2] * 3
    assert windows["t_start_s"].tolist() == [10.0, 10.5, 11.0]


def test_trembling_window_has_higher_vertical_freeze_index_than_walking():
    t = np.arange(128)
    trembling = recording(128, vert=1000 + np.sin(2 * np.pi * 5.0 * t / FS))
    walking = recording(128)
    fi = lambda rec: extract_windows(rec, FS, window_s=2, step_s=0.5)["freeze_index_vert"].item()
    assert fi(trembling) > 10 > 0.1 > fi(walking)


def test_features_are_finite_even_for_a_motionless_sensor():
    still = recording(128, vert=np.full(128, 1000.0))
    still[["ankle_fwd", "ankle_lat"]] = 0.0
    windows = extract_windows(still, FS, window_s=2, step_s=0.5)
    features = windows.drop(columns=IDENTITY)
    assert np.isfinite(features.to_numpy(float)).all()


def test_standing_still_has_far_less_total_power_than_walking():
    # The Freeze Index alone cannot tell standing from freezing; total
    # 0.5-8 Hz power is the gate the Moore/Bächlin rule uses for that.
    still = recording(128, vert=np.full(128, 1000.0))
    still[["ankle_fwd", "ankle_lat"]] = 0.0
    power = lambda rec: extract_windows(rec, FS, window_s=2, step_s=0.5)["power_total_vert"].item()
    assert power(still) < 1e-6 < power(recording(128))


def test_too_short_recording_gives_empty_table_with_the_usual_columns():
    windows = extract_windows(recording(100), FS, window_s=2, step_s=0.5)
    assert windows.empty
    assert {"subject", "t_start_s", "label", "freeze_index_vert"} <= set(windows.columns)
