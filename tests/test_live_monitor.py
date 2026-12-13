"""The dashboard's live monitor: the virtual-insole demo running in the background, read through snapshots."""

import pandas as pd

from src.daphnet import FS
from src.dashboard.live import LiveMonitor
from src.features import FEATURE_COLUMNS
from src.stream.store import EventStore
from tests.stream_helpers import FreezeIndexProbability, alternating_gait

BUNDLE = {"model": FreezeIndexProbability(), "feature_columns": FEATURE_COLUMNS, "fs": FS,
          "window_s": 2.0, "step_s": 0.5, "threshold": 0.5, "smoothing_windows": 4}


def test_finished_run_shows_recent_waveform_every_decision_and_the_stored_cues(tmp_path):
    recording = alternating_gait(20 * FS)
    monitor = LiveMonitor(recording, BUNDLE, db=tmp_path / "events.db", speed=40.0, force_queue=True,
                          waveform_s=5.0)
    monitor.start()
    assert monitor.wait(30)

    snap = monitor.snapshot()
    assert snap.status == "done", snap.error
    assert snap.progress == 1.0
    # The waveform keeps the last 5 s of samples, ending at the recording's last sample.
    assert len(snap.samples) == 5 * FS
    assert snap.samples["t_s"].iloc[-1] == recording["time_ms"].iloc[-1] / 1000
    assert snap.decisions["cue"].sum() == len(snap.cues) >= 1
    assert len(snap.decisions) == 37  # 2 s windows every 0.5 s over 20 s
    assert snap.summary["n_windows"] == 37
    with EventStore(tmp_path / "events.db") as store:
        assert len(store.cues(snap.session_id)) == len(snap.cues)


def test_stopping_ends_the_session_early_and_keeps_what_was_detected(tmp_path):
    recording = alternating_gait(60 * FS)
    monitor = LiveMonitor(recording, BUNDLE, db=tmp_path / "events.db", speed=10.0, force_queue=True)
    monitor.start()
    while monitor.snapshot().progress < 0.1:
        assert not monitor.wait(0.05)
    monitor.stop()
    assert monitor.wait(10)

    snap = monitor.snapshot()
    assert snap.status == "stopped"
    assert 0 < len(snap.decisions) < 237  # a full 60 s run has 237 windows
    with EventStore(tmp_path / "events.db") as store:
        session = store.sessions().set_index("id").loc[snap.session_id]
    assert pd.notna(session["ended_at"])
    assert session["n_windows"] == len(snap.decisions)


def test_a_failure_in_the_background_is_reported_not_lost(tmp_path):
    broken = {**BUNDLE, "feature_columns": ["no_such_feature"]}
    monitor = LiveMonitor(alternating_gait(10 * FS), broken, db=tmp_path / "events.db", speed=40.0,
                          force_queue=True)
    monitor.start()
    assert monitor.wait(30)

    snap = monitor.snapshot()
    assert snap.status == "error"
    assert "no_such_feature" in snap.error
