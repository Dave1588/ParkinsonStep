"""Spectral and statistical features of ankle-acceleration windows."""

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view
from scipy.stats import kurtosis

from src.daphnet import ANKLE_AXES, IDENTITY

LOCOMOTOR_BAND = (0.5, 3.0)  # Hz, normal walking rhythm
FREEZE_BAND = (3.0, 8.0)  # Hz, trembling during freezing of gait
_DIVISION_EPS = 1e-12  # keeps the Freeze Index finite when there is no locomotor power
_MOTIONLESS_STD = 1e-9  # below this a window is treated as perfectly still

# Source column -> feature-name suffix ("ankle_vert" -> "vert"); "mag" is the
# vector magnitude of all three axes.
CHANNELS = {axis: axis.removeprefix("ankle_") for axis in ANKLE_AXES}
_STATS = ["mean", "std", "kurtosis", "power_loco", "power_freeze", "power_total", "freeze_index"]
FEATURE_COLUMNS = [f"{stat}_{suffix}" for suffix in [*CHANNELS.values(), "mag"] for stat in _STATS]
COLUMNS = [*IDENTITY, "t_start_s", "fog_fraction", "label", *FEATURE_COLUMNS]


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


def _freeze_ratio(loco, freeze):
    return freeze / (loco + _DIVISION_EPS)


def freeze_index(signal: np.ndarray, fs: float) -> float:
    """Freeze Index (Moore et al., 2008): freeze-band power / locomotor-band power."""
    return float(_freeze_ratio(*_band_powers(signal, fs)))


def _channel_features(windows: np.ndarray, fs: float, suffix: str) -> dict[str, np.ndarray]:
    """Features of one channel; `windows` has shape (n_windows, window_len)."""
    loco, freeze = _band_powers(windows, fs)
    std = windows.std(axis=1)
    # A motionless window has undefined kurtosis; treat it as no tailedness (0).
    kurt = np.zeros(len(windows))
    moving = std > _MOTIONLESS_STD
    kurt[moving] = kurtosis(windows[moving], axis=1)
    return {
        f"mean_{suffix}": windows.mean(axis=1),
        f"std_{suffix}": std,
        f"kurtosis_{suffix}": kurt,
        f"power_loco_{suffix}": loco,
        f"power_freeze_{suffix}": freeze,
        # 0.5-8 Hz: separates standing still from freezing (Bächlin et al., 2010).
        f"power_total_{suffix}": loco + freeze,
        f"freeze_index_{suffix}": _freeze_ratio(loco, freeze),
    }


def window_features(samples: np.ndarray, fs: float) -> dict[str, float]:
    """Features of one window, as `extract_windows` computes them; keys in `FEATURE_COLUMNS` order.

    `samples` has shape (window_len, 3), columns in `ANKLE_AXES` order. This is
    what the live insole uses, one window at a time.
    """
    samples = np.asarray(samples, dtype=float)
    features = _all_channel_features({suffix: samples[None, :, i] for i, suffix in enumerate(CHANNELS.values())}, fs)
    return {column: float(features[column][0]) for column in FEATURE_COLUMNS}


def _all_channel_features(axes: dict[str, np.ndarray], fs: float) -> dict[str, np.ndarray]:
    """Features of the three axes plus their vector magnitude; each array is (n_windows, window_len)."""
    channels = {**axes, "mag": np.sqrt(sum(axis_windows ** 2 for axis_windows in axes.values()))}
    features = {}
    for suffix, channel_windows in channels.items():
        features.update(_channel_features(channel_windows, fs, suffix))
    return features


def _segment_windows(seg: pd.DataFrame, fs: float, size: int, step: int, fog_threshold: float) -> pd.DataFrame:
    def windowed(values):
        return sliding_window_view(np.asarray(values, dtype=float), size)[::step]

    features = _all_channel_features({suffix: windowed(seg[axis]) for axis, suffix in CHANNELS.items()}, fs)
    fog_fraction = windowed(seg["fog"]).mean(axis=1)

    out = {key: seg[key].iloc[0] for key in IDENTITY}
    out["t_start_s"] = seg["time_ms"].to_numpy()[: len(fog_fraction) * step : step] / 1000.0
    out["fog_fraction"] = fog_fraction
    out["label"] = (fog_fraction >= fog_threshold).astype(int)
    out.update(features)
    return pd.DataFrame(out, columns=COLUMNS)


def segments(windows: pd.DataFrame):
    """Yield (identity, rows) for each contiguous segment of a window table, rows in time order.

    `rows` keeps the original index labels of `windows`, so results can be
    written back by position after `windows.reset_index(drop=True)`.
    """
    ordered = windows.sort_values([*IDENTITY, "t_start_s"], kind="stable")
    yield from ordered.groupby(IDENTITY, sort=True)


def extract_windows(recording: pd.DataFrame, fs: float, *, window_s: float = 2.0,
                    step_s: float = 0.5, fog_threshold: float = 0.5) -> pd.DataFrame:
    """Slide fixed-length windows over each contiguous segment and compute features.

    `recording` is the output of `daphnet.load_recording` (possibly several
    concatenated). Windows never cross a subject, run or segment boundary. A
    window's label is 1 (freezing) when at least `fog_threshold` of its samples
    are freezing; the raw fraction is kept in `fog_fraction` so the rule can be
    re-applied later. Always returns the columns in `COLUMNS`, even when empty.
    """
    size, step = round(window_s * fs), round(step_s * fs)
    parts = [
        _segment_windows(seg, fs, size, step, fog_threshold)
        for _, seg in recording.groupby(IDENTITY, sort=True)
        if len(seg) >= size
    ]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=COLUMNS)
