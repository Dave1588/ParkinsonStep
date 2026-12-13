"""Live FoG detection: sliding window -> features -> model -> smoothing -> cue."""

import time
from collections import deque

import numpy as np
import pandas as pd

from src.daphnet import IDENTITY
from src.detection import StreamingSmoother
from src.features import window_features
from src.stream.messages import Decision, Sample


class LiveDetector:
    """Feeds on samples one at a time and returns a `Decision` whenever a window completes.

    Windows and smoothing restart at each new (subject, run, segment), exactly as
    the offline experiments treat contiguous segments, so the live alarms equal
    `detection.alarms_from_probabilities` on the same data. A gap in `t_s` (a
    packet lost in transit) also restarts them: a window only ever spans
    contiguous samples (docs/adr/0001-window-labelling.md).
    """

    def __init__(self, model, feature_columns: list[str], *, fs: float, window_s: float, step_s: float,
                 threshold: float, smoothing: int):
        self._model = model
        self._feature_columns = list(feature_columns)
        self._fs = fs
        self._window_s = window_s
        self._size, self._step = round(window_s * fs), round(step_s * fs)
        self._threshold = threshold
        self._max_step_s = 1.5 / fs  # Daphnet steps are 15-16 ms; anything longer is a gap
        self._buffer: deque[Sample] = deque(maxlen=self._size)
        self._smoother = StreamingSmoother(smoothing)
        self._stream_key = None
        self._seen = 0
        self._alarm_on = False

    @classmethod
    def from_bundle(cls, bundle: dict) -> "LiveDetector":
        """Build from the dict saved by `experiments.run_all` (models/fog_detector.joblib)."""
        return cls(bundle["model"], bundle["feature_columns"], fs=bundle["fs"], window_s=bundle["window_s"],
                   step_s=bundle["step_s"], threshold=bundle["threshold"],
                   smoothing=bundle["smoothing_windows"])

    def push(self, sample: Sample) -> Decision | None:
        """Add one sample; return the verdict if it completes a window, else None."""
        key = tuple(getattr(sample, column) for column in IDENTITY)
        gap = bool(self._buffer) and sample.t_s - self._buffer[-1].t_s > self._max_step_s
        if key != self._stream_key or gap:
            self._start_segment(key)
        self._buffer.append(sample)
        self._seen += 1
        if self._seen < self._size or (self._seen - self._size) % self._step:
            return None
        return self._decide()

    def _start_segment(self, key: tuple) -> None:
        self._stream_key = key
        self._buffer.clear()
        self._smoother.reset()
        self._seen = 0
        self._alarm_on = False

    def _decide(self) -> Decision:
        window = list(self._buffer)
        features = window_features(np.array([s.acc for s in window]), self._fs)
        X = pd.DataFrame([features])[self._feature_columns]
        probability = float(self._model.predict_proba(X)[0, 1])
        smoothed = self._smoother.update(probability)
        alarm = smoothed >= self._threshold
        cue = alarm and not self._alarm_on
        self._alarm_on = alarm
        first, last = window[0], window[-1]
        return Decision(
            subject=first.subject, run=first.run, segment=first.segment,
            t_end_s=first.t_s + self._window_s,
            probability=probability, smoothed=smoothed, alarm=alarm, cue=cue,
            fog_fraction=sum(s.fog for s in window) / len(window),
            sensed_at=last.sensed_at, decided_at=time.time(),
        )
