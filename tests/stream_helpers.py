"""Synthetic gait recordings and a stand-in model shared by the streaming tests."""

import socket

import numpy as np
import pandas as pd

from src.daphnet import FS


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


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
