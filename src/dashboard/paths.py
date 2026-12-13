"""Where the dashboard reads and writes. Module attributes, read at use, so tests can point them elsewhere."""

import json

from src.agent.__main__ import REPORTS_DIR, ROOT
from src.stream.demo import DATASET_DIR, DB_PATH, MODEL_PATH  # DB_PATH: live-demo events and the caregiver log

RESULTS_DIR = ROOT / "results"
__all__ = ["DATASET_DIR", "DB_PATH", "MODEL_PATH", "REPORTS_DIR", "RESULTS_DIR", "ROOT", "run_config"]


def run_config() -> dict:
    """Settings of the last `python -m experiments.run_all` (window, step, threshold, smoothing, seed); {} if none."""
    path = RESULTS_DIR / "run_config.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
