"""Simulated cueing: what the insole would do when freezing is detected (no hardware)."""

from src.stream.messages import Decision

_ACTION = {
    "vibration": "震動提示 bzz-bzz-bzz（節律 1.8 Hz）",
    "voice": "語音提示：「跨大步，一、二、一、二」",
}
CUE_MODES = tuple(_ACTION)


def check_cue_mode(mode: str) -> str:
    if mode not in CUE_MODES:
        raise ValueError(f"unknown cue mode {mode!r}; choose from {CUE_MODES}")
    return mode


def cue_text(d: Decision, mode: str) -> str:
    """One console line announcing a cue."""
    check_cue_mode(mode)
    truth = "真凍結" if d.fog_fraction > 0 else "此刻無凍結標註"
    return (f">>> {_ACTION[mode]}  | {d.subject} run {d.run} t={d.t_end_s:7.1f}s"
            f"  p={d.smoothed:.2f}  延遲 {d.latency_s * 1000:.0f} ms  ({truth})")
