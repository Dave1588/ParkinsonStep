"""What travels from the virtual insole to the detector, and what the detector decides."""

import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Sample:
    """One 64 Hz ankle-accelerometer reading.

    `t_s` is the recording's own clock; `sensed_at` is the wall-clock time
    (time.time()) at which the virtual insole measured it, the start of the
    end-to-end latency. `fog` is the dataset's annotation, carried only so
    the demo can show whether a cue was right; the detector never reads it.
    """

    subject: str
    run: int
    segment: int
    t_s: float
    acc: tuple[float, float, float]  # ANKLE_AXES order, mg
    fog: bool
    sensed_at: float = 0.0


@dataclass(frozen=True)
class Decision:
    """The detector's verdict on one window, available when the window ends."""

    subject: str
    run: int
    segment: int
    t_end_s: float  # recording clock
    probability: float  # model output for this window
    smoothed: float  # causal moving average that the threshold is applied to
    alarm: bool
    cue: bool  # True only on the window where an alarm starts
    fog_fraction: float  # ground truth, for display and evaluation only
    sensed_at: float  # wall clock of the window's last sample
    decided_at: float  # wall clock when the verdict was ready

    @property
    def latency_s(self) -> float:
        """End-to-end latency: last sample measured -> verdict ready."""
        return self.decided_at - self.sensed_at


def encode_packet(samples: list[Sample]) -> bytes:
    """JSON payload of one bus message; an empty list marks the end of the stream."""
    return json.dumps([asdict(s) for s in samples], separators=(",", ":")).encode()


def decode_packet(payload: bytes) -> list[Sample]:
    """Inverse of `encode_packet`."""
    return [Sample(**{**d, "acc": tuple(d["acc"])}) for d in json.loads(payload)]
