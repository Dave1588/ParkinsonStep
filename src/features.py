"""Spectral and statistical features of ankle-acceleration windows."""

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view
from scipy.stats import kurtosis

LOCOMOTOR_BAND = (0.5, 3.0)  # Hz, normal walking rhythm
FREEZE_BAND = (3.0, 8.0)  # Hz, trembling during freezing of gait
_EPS = 1e-12

# Source column -> feature-name suffix; "mag" is the vector magnitude of all three.
CHANNELS = {"ankle_fwd": "fwd", "ankle_vert": "vert", "ankle_lat": "lat"}
_GROUP = ["subject", "run", "segment"]


def _power_spectrum(x: np.ndarray, fs: float) -> tuple[np.ndarray, np.ndarray]:
    """One-sided power spectrum along the last axis of Hann-tapered, mean-removed signals."""
    x = np.asarray(x, dtype=float)
    x = (x - x.mean(axis=-1, keepdims=True)) * np.hanning(x.shape[-1])
    power = np.abs(np.fft.rfft(x, axis=-1)) ** 2
    freqs = np.fft.rfftfreq(x.shape[-1], d=1.0 / fs)
    return freqs, power


def _band_powers(x: np.ndarray, fs: float) -> tuple[np.ndarray, np.ndarray]:
    """(locomotor, freeze) band power along the last axis.

    Bands are [0.5, 3) and [3, 8] Hz so the shared 3 Hz bin is counted once.
    """
    freqs, power = _power_spectrum(x, fs)
    loco = (freqs >= LOCOMOTOR_BAND[0]) & (freqs < LOCOMOTOR_BAND[1])
    freeze = (freqs >= FREEZE_BAND[0]) & (freqs <= FREEZE_BAND[1])
    return power[..., loco].sum(axis=-1), power[..., freeze].sum(axis=-1)


def freeze_index(signal: np.ndarray, fs: float) -> float:
    """Freeze Index (Moore et al., 2008): freeze-band power / locomotor-band power."""
    loco, freeze = _band_powers(signal, fs)
    return float(freeze / (loco + _EPS))


def _channel_features(windows: np.ndarray, fs: float, suffix: str) -> dict[str, np.ndarray]:
    """Features of one channel; `windows` has shape (n_windows, window_len)."""
    loco, freeze = _band_powers(windows, fs)
    std = windows.std(axis=1)
    # A motionless window has undefined kurtosis; treat it as no tailedness (0).
    kurt = np.zeros(len(windows))
    moving = std > 1e-9
    kurt[moving] = kurtosis(windows[moving], axis=1)
    return {
        f"mean_{suffix}": windows.mean(axis=1),
        f"std_{suffix}": std,
        f"kurtosis_{suffix}": kurt,
        f"power_loco_{suffix}": loco,
        f"power_freeze_{suffix}": freeze,
        f"freeze_index_{suffix}": freeze / (loco + _EPS),
    }


def _segment_windows(seg: pd.DataFrame, fs: float, size: int, step: int, fog_threshold: float) -> pd.DataFrame:
    def windowed(values):
        return sliding_window_view(np.asarray(values, dtype=float), size)[::step]

    axes = {suffix: windowed(seg[col]) for col, suffix in CHANNELS.items()}
    axes["mag"] = np.sqrt(sum(w ** 2 for w in axes.values()))
    fog_fraction = windowed(seg["fog"]).mean(axis=1)

    out = {
        "subject": seg["subject"].iloc[0],
        "run": seg["run"].iloc[0],
        "segment": seg["segment"].iloc[0],
        "t_start_s": seg["time_ms"].to_numpy()[: len(fog_fraction) * step : step] / 1000.0,
        "fog_fraction": fog_fraction,
        "label": (fog_fraction >= fog_threshold).astype(int),
    }
    for suffix, w in axes.items():
        out.update(_channel_features(w, fs, suffix))
    return pd.DataFrame(out)


def extract_windows(rec: pd.DataFrame, fs: float, *, window_s: float = 2.0,
                    step_s: float = 0.5, fog_threshold: float = 0.5) -> pd.DataFrame:
    """Slide fixed-length windows over each contiguous segment and compute features.

    `rec` is the output of `daphnet.load_recording` (possibly several concatenated).
    Windows never cross a subject, run or segment boundary. A window's label is 1
    (freezing) when at least `fog_threshold` of its samples are freezing; the raw
    fraction is kept in `fog_fraction` so the rule can be re-applied later.
    """
    size, step = round(window_s * fs), round(step_s * fs)
    parts = [
        _segment_windows(seg, fs, size, step, fog_threshold)
        for _, seg in rec.groupby(_GROUP, sort=True)
        if len(seg) >= size
    ]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
