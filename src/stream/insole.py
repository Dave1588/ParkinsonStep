"""The virtual insole: replays a Daphnet recording as a live 64 Hz sample stream."""

import dataclasses
import time
from typing import Callable, Iterable, Iterator

import pandas as pd

from src.daphnet import ANKLE_AXES
from src.stream.messages import Sample

PACKET_SIZE = 8  # samples per message: 125 ms of data at 1x, like a BLE IMU batching its readings


def samples_from_recording(recording: pd.DataFrame) -> Iterator[Sample]:
    """Samples of a `daphnet.load_recording` table in row order, not yet stamped with `sensed_at`."""
    columns = ["subject", "run", "segment", "time_ms", *ANKLE_AXES, "fog"]
    for subject, run, segment, time_ms, fwd, vert, lat, fog in recording[columns].itertuples(index=False):
        yield Sample(str(subject), int(run), int(segment), time_ms / 1000.0,
                     (float(fwd), float(vert), float(lat)), bool(fog))


def replay(samples: Iterable[Sample], publish: Callable[[list[Sample]], None], *, fs: float,
           speed: float = 1.0, packet_size: int = PACKET_SIZE,
           clock: Callable[[], float] = time.time, sleep: Callable[[float], None] = time.sleep) -> int:
    """Publish `samples` in packets at `fs * speed` samples per second; returns the number sent.

    Sample i counts as measured at start + (i + 1) / (fs * speed), and each is
    stamped with that time as `sensed_at`. A packet goes out once its last
    sample is measured, so batching and any lag of this loop show up in the
    end-to-end latency instead of being hidden.
    """
    if speed <= 0 or packet_size < 1:
        raise ValueError("speed must be > 0 and packet_size >= 1")
    period = 1.0 / (fs * speed)
    start = clock()
    packet: list[Sample] = []
    sent = 0

    def flush():
        nonlocal sent
        due = start + (sent + len(packet)) * period
        if (wait := due - clock()) > 0:
            sleep(wait)
        last = len(packet) - 1
        publish([dataclasses.replace(s, sensed_at=due - (last - j) * period) for j, s in enumerate(packet)])
        sent += len(packet)
        packet.clear()

    for sample in samples:
        packet.append(sample)
        if len(packet) == packet_size:
            flush()
    if packet:
        flush()
    return sent
