"""Freeze Index (Moore et al., 2008): power in the 3-8 Hz freeze band
divided by power in the 0.5-3 Hz locomotor band."""

import numpy as np
import pytest

from src.daphnet import FS
from src.features import freeze_index

T =np.arange(2 * FS) / FS  # one 2-second window


def sine(freq_hz, amplitude=1.0):
    return amplitude * np.sin(2 * np.pi * freq_hz * T)


def test_trembling_in_freeze_band_gives_high_index():
    assert freeze_index(sine(5.0), FS) > 10


def test_walking_rhythm_in_locomotor_band_gives_low_index():
    assert freeze_index(sine(1.5), FS) < 0.1


def test_equal_power_in_both_bands_gives_index_near_one():
    assert freeze_index(sine(1.5) + sine(5.0), FS) == pytest.approx(1.0, rel=0.05)


def test_index_ignores_constant_offset_such_as_gravity():
    # The vertical axis carries ~1000 mg of gravity; it must not count as locomotion.
    assert freeze_index(sine(5.0) + 1000.0, FS) == pytest.approx(freeze_index(sine(5.0), FS), rel=1e-6)


def test_still_signal_does_not_divide_by_zero():
    assert np.isfinite(freeze_index(np.zeros_like(T), FS))
