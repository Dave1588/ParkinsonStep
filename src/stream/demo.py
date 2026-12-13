"""One-command virtual-insole demo: replay -> MQTT -> live detection -> cue -> event database.

    python -m src.stream.demo --subject S01 --speed 10

Needs data/raw (python -m src.build_features) and models/fog_detector.joblib
(python -m experiments.run_all).
"""

import argparse
import dataclasses
import logging
import sys
import threading
import time
from pathlib import Path
from typing import Callable

import joblib
import pandas as pd

from src.daphnet import load_recording
from src.stream.bus import open_bus
from src.stream.cues import CUE_MODES, check_cue_mode, cue_text
from src.stream.insole import PACKET_SIZE, replay, samples_from_recording
from src.stream.live import LiveDetector
from src.stream.messages import Decision, Sample, decode_packet, encode_packet
from src.stream.store import EventStore

ROOT = Path(__file__).resolve().parents[2]
DATASET_DIR = ROOT / "data" / "raw" / "dataset_fog_release" / "dataset"
MODEL_PATH = ROOT / "models" / "fog_detector.joblib"
DB_PATH = ROOT / "data" / "events.db"
LATENCY_BUDGET_MS = 1000.0
# Above this the detector (one window ~10 ms) can fall behind and windows queue,
# so measured latency reflects the replay speed, not the system at 1x.
MAX_REALISTIC_SPEED = 20.0
_DRAIN_TIMEOUT_S = 30.0

log = logging.getLogger(__name__)


def run_demo(recording: pd.DataFrame, bundle: dict, *, store: EventStore, speed: float = 1.0,
             cue_mode: str = "vibration", host: str = "127.0.0.1", port: int = 1883,
             embedded_broker: bool = True, force_queue: bool = False, packet_size: int = PACKET_SIZE,
             announce: Callable[[str], None] = print,
             observe: Callable[[list[Sample], list[Decision]], None] | None = None,
             stop: threading.Event | None = None) -> dict:
    """Stream `recording` through the bus into the live detector; returns the session summary.

    Every window verdict goes to `store`; each cue is announced and stored as an
    event. A cue's latency runs to the moment it was announced (detect -> cue).
    `observe`, if given, sees each delivered packet's samples and the verdicts
    they completed (on the bus thread). Setting `stop` ends the replay early;
    what was already sent is still detected and the session is closed as usual
    (`stopped` in the summary).
    """
    check_cue_mode(cue_mode)
    detector = LiveDetector.from_bundle(bundle)
    subject = str(recording["subject"].iloc[0])
    finished = threading.Event()
    errors: list[BaseException] = []

    with open_bus(host=host, port=port, embedded_broker=embedded_broker, force_queue=force_queue) as bus:
        transport = bus.kind
        session = store.start_session(subject, speed=speed, transport=transport, cue_mode=cue_mode)

        def on_packet(payload: bytes) -> None:
            if finished.is_set():  # after an error or the end marker, ignore stragglers
                return
            try:
                samples = decode_packet(payload)
                if not samples:  # end of stream
                    finished.set()
                    return
                decisions = []
                for sample in samples:
                    decision = detector.push(sample)
                    if decision is None:
                        continue
                    if decision.cue:
                        announce(cue_text(decision, cue_mode))
                        decision = dataclasses.replace(decision, decided_at=time.time())
                    store.record(session, decision)
                    decisions.append(decision)
                if observe is not None:
                    observe(samples, decisions)
            except BaseException as error:  # surface it on the main thread instead of losing it in the bus
                errors.append(error)
                finished.set()

        def publish(packet: list[Sample]) -> None:
            if stop is not None and stop.is_set():
                raise _Stopped
            bus.publish(encode_packet(packet))

        stopped = False
        try:
            bus.subscribe(on_packet)
            try:
                replay(samples_from_recording(recording), publish, fs=bundle["fs"], speed=speed,
                       packet_size=packet_size)
            except _Stopped:
                stopped = True
            bus.publish(encode_packet([]), reliable=True)
            if not finished.wait(_DRAIN_TIMEOUT_S):
                errors.append(TimeoutError("the detector did not receive the end of the stream"))
        finally:
            finished.set()
            summary = store.end_session(session)

    if errors:
        raise errors[0]
    return {"session_id": session, "subject": subject, "transport": transport, "stopped": stopped, **summary}


class _Stopped(Exception):
    """Raised inside the replay loop when `run_demo`'s `stop` is set."""


def load_subject(subject: str, dataset_dir: Path = DATASET_DIR) -> pd.DataFrame:
    """All runs of one subject, concatenated in run order."""
    paths = sorted(Path(dataset_dir).glob(f"{subject}R*.txt"))
    if not paths:
        raise SystemExit(f"no recordings for {subject} in {dataset_dir}; run: python -m src.build_features")
    return pd.concat([load_recording(p) for p in paths], ignore_index=True)


def excerpt(recording: pd.DataFrame, *, fs: float, minutes: float | None, start_s: float | None) -> pd.DataFrame:
    """`minutes` of the stream starting at `start_s` (stream seconds); None starts 30 s before the first freeze."""
    if start_s is None:
        fog_rows = recording.index[recording["fog"].to_numpy()]
        start_s = max(0.0, fog_rows[0] / fs - 30.0) if len(fog_rows) else 0.0
    first = int(start_s * fs)
    last = len(recording) if minutes is None else first + int(minutes * 60 * fs)
    return recording.iloc[first:last].reset_index(drop=True)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--subject", default="S01", help="Daphnet subject, S01-S10 (default S01)")
    parser.add_argument("--speed", type=float, default=1.0, help="replay speed; 1 = real time (64 Hz)")
    parser.add_argument("--minutes", type=float, default=3.0, help="minutes of recording to stream; 0 = all")
    parser.add_argument("--start", type=float, default=None,
                        help="start offset in seconds (default: 30 s before the first freeze)")
    parser.add_argument("--cue", choices=CUE_MODES, default="vibration", help="simulated cue")
    parser.add_argument("--db", type=Path, default=DB_PATH, help="event database (SQLite)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=1883)
    parser.add_argument("--external-broker", action="store_true",
                        help="use a broker already running at --host:--port instead of the embedded amqtt")
    parser.add_argument("--queue", action="store_true", help="skip MQTT; use the in-process queue")
    args = parser.parse_args(argv)

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if args.speed > MAX_REALISTIC_SPEED:
        print(f"注意：超過 {MAX_REALISTIC_SPEED:g} 倍速時視窗會排隊等待推論，量到的延遲反映的是倍速，"
              "不是 1 倍速下的系統表現。")
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    if not MODEL_PATH.exists():
        raise SystemExit(f"{MODEL_PATH} not found; run: python -m experiments.run_all")
    bundle = joblib.load(MODEL_PATH)
    recording = excerpt(load_subject(args.subject), fs=bundle["fs"],
                        minutes=args.minutes or None, start_s=args.start)
    duration_s = len(recording) / bundle["fs"]
    print(f"虛擬鞋墊 {args.subject}：重播 {duration_s:.0f} 秒資料，{args.speed:g} 倍速"
          f"（約 {duration_s / args.speed:.0f} 秒），提示方式 {args.cue}")

    with EventStore(args.db) as store:
        summary = run_demo(recording, bundle, store=store, speed=args.speed, cue_mode=args.cue,
                           host=args.host, port=args.port, embedded_broker=not args.external_broker,
                           force_queue=args.queue)
    within = summary["latency_max_ms"] is not None and summary["latency_max_ms"] < LATENCY_BUDGET_MS
    print(f"\n傳輸：{summary['transport']}　視窗：{summary['n_windows']}　提示：{summary['n_cues']}")
    if summary["n_windows"]:
        print(f"端到端延遲（ms）：p50 {summary['latency_p50_ms']:.1f}　p95 {summary['latency_p95_ms']:.1f}"
              f"　max {summary['latency_max_ms']:.1f}　→ {'符合' if within else '超過'} < 1 秒要求")
    print(f"事件已寫入 {args.db}（session {summary['session_id']}）")


if __name__ == "__main__":
    main()
