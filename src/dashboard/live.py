"""The virtual-insole demo running in the background of the dashboard.

Streamlit reruns the page script on every interaction, so the stream cannot live in the script itself.
`LiveMonitor` runs `stream.demo.run_demo` on its own thread and keeps what the page needs (the last few
seconds of waveform, every window verdict, the cues) behind a lock; the page reads it with `snapshot()`.
"""

import threading
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

import joblib
import pandas as pd

from src.daphnet import ANKLE_AXES
from src.dashboard import paths
from src.stream.demo import excerpt, load_subject, run_demo
from src.stream.messages import Decision, Sample
from src.stream.store import EventStore

SAMPLE_COLUMNS = ["t_s", *ANKLE_AXES, "fog"]
DECISION_COLUMNS = ["t_end_s", "probability", "smoothed", "alarm", "cue", "fog_fraction", "latency_ms"]


class MissingInputs(Exception):
    """The dataset or the trained detector is not there yet; the message says which command makes it."""


def load_demo_inputs(subject: str, minutes: float) -> tuple[pd.DataFrame, dict]:
    """The recording excerpt and detector bundle `python -m src.stream.demo` would use (starting 30 s before
    the subject's first freeze)."""
    if not paths.MODEL_PATH.exists():
        raise MissingInputs("找不到訓練好的偵測器，請先執行：python -m experiments.run_all")
    if not any(paths.DATASET_DIR.glob(f"{subject}R*.txt")):
        raise MissingInputs("找不到 Daphnet 原始資料，請先執行：python -m src.build_features")
    bundle = joblib.load(paths.MODEL_PATH)
    recording = excerpt(load_subject(subject, paths.DATASET_DIR), fs=bundle["fs"], minutes=minutes or None,
                        start_s=None)
    return recording, bundle


@dataclass(frozen=True)
class Snapshot:
    status: str  # idle, running, done, stopped or error
    progress: float  # fraction of the recording delivered to the detector, 0-1
    samples: pd.DataFrame  # SAMPLE_COLUMNS, the last `waveform_s` seconds
    decisions: pd.DataFrame  # DECISION_COLUMNS, every window verdict so far
    cues: list[str] = field(default_factory=list)  # announcements, oldest first
    session_id: int | None = None  # known once the run has ended
    summary: dict | None = None  # run_demo's summary once the run has ended
    error: str | None = None


class LiveMonitor:
    """Runs one demo session in the background; safe to read from the page while it runs."""

    def __init__(self, recording: pd.DataFrame, bundle: dict, *, db: Path, speed: float = 1.0,
                 cue_mode: str = "vibration", force_queue: bool = False,
                 waveform_s: float = 10.0):
        self._recording = recording
        self._bundle = bundle
        self._db = Path(db)
        self._options = dict(speed=speed, cue_mode=cue_mode, force_queue=force_queue)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._samples: deque[tuple] = deque(maxlen=max(1, round(waveform_s * bundle["fs"])))
        self._decisions: list[tuple] = []
        self._cues: list[str] = []
        self._delivered = 0
        self._status = "idle"
        self._summary: dict | None = None
        self._error: str | None = None

    def start(self) -> None:
        if self._thread is not None:
            raise RuntimeError("a LiveMonitor runs once; make a new one for another session")
        self._status = "running"
        self._thread = threading.Thread(target=self._run, name="live-monitor", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Ask the replay to end; the session is closed with what was detected so far."""
        self._stop.set()

    def wait(self, timeout: float | None = None) -> bool:
        """True once the run has ended (or never started)."""
        if self._thread is not None:
            self._thread.join(timeout)
        return self._thread is None or not self._thread.is_alive()

    def snapshot(self) -> Snapshot:
        with self._lock:
            return Snapshot(
                status=self._status,
                progress=self._delivered / len(self._recording) if len(self._recording) else 1.0,
                samples=pd.DataFrame(list(self._samples), columns=SAMPLE_COLUMNS),
                decisions=pd.DataFrame(self._decisions, columns=DECISION_COLUMNS),
                cues=list(self._cues),
                session_id=self._summary["session_id"] if self._summary else None,
                summary=dict(self._summary) if self._summary else None,
                error=self._error,
            )

    # ---- background thread -----------------------------------------------------------------------------------
    def _announce(self, text: str) -> None:
        with self._lock:
            self._cues.append(text)

    def _observe(self, samples: list[Sample], decisions: list[Decision]) -> None:
        with self._lock:
            self._samples.extend((s.t_s, *s.acc, s.fog) for s in samples)
            self._decisions.extend((d.t_end_s, d.probability, d.smoothed, d.alarm, d.cue, d.fog_fraction,
                                    d.latency_s * 1000.0) for d in decisions)
            self._delivered += len(samples)

    def _run(self) -> None:
        try:
            with EventStore(self._db) as store:
                summary = run_demo(self._recording, self._bundle, store=store, announce=self._announce,
                                   observe=self._observe, stop=self._stop, **self._options)
        except Exception as error:  # noqa: BLE001 - shown on the page instead of dying with the thread
            with self._lock:
                self._status, self._error = "error", f"{type(error).__name__}: {error}"
            return
        with self._lock:
            self._summary = summary
            self._status = "stopped" if summary["stopped"] else "done"
