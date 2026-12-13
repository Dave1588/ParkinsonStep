"""End to end: virtual insole -> bus -> live detector -> cue -> event database."""

import socket

import pandas as pd
import pytest

from src.daphnet import FS
from src.features import FEATURE_COLUMNS
from src.stream.demo import run_demo
from src.stream.store import EventStore
from tests.test_live_detector import FreezeIndexProbability, alternating_gait

BUNDLE = {"model": FreezeIndexProbability(), "feature_columns": FEATURE_COLUMNS, "fs": FS,
          "window_s": 2.0, "step_s": 0.5, "threshold": 0.5, "smoothing_windows": 4}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.mark.parametrize("force_queue", [False, True], ids=["mqtt", "queue"])
def test_replay_writes_cues_and_sub_second_latency_to_the_database(tmp_path, force_queue):
    recording = pd.concat([alternating_gait(20 * FS, segment=1), alternating_gait(10 * FS, segment=2, seed=1)],
                          ignore_index=True)
    announced = []
    with EventStore(tmp_path / "events.db") as store:
        summary = run_demo(recording, BUNDLE, store=store, speed=30.0, cue_mode="vibration",
                           port=free_port(), force_queue=force_queue, announce=announced.append)

        assert summary["transport"] == ("queue" if force_queue else "mqtt")
        assert summary["n_windows"] == 37 + 17  # 2 s windows every 0.5 s over 20 s and 10 s
        cues = store.cues(summary["session_id"])
        windows = store.windows(summary["session_id"])

    assert len(cues) >= 2
    assert len(announced) == len(cues)
    assert summary["n_cues"] == len(cues)
    assert len(windows) == summary["n_windows"]
    assert summary["latency_max_ms"] < 1000
    assert (windows["latency_ms"] >= 0).all()
