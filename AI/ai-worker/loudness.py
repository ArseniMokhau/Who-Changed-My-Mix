"""Loudness as broadcasters measure it, in LUFS (ITU-R BS.1770-4), for mono sound.

The meter first filters the sound the way the head and the ear do, then averages the power of 0.4 s blocks and
ignores the quiet ones, so that a long silence does not make a song look quieter."""

import numpy as np
from scipy.signal import lfilter

BLOCK_SEC, OVERLAP = 0.4, 4  # a new block every 0.1 s
SILENCE_LUFS = -70.0
RELATIVE_GATE = -10.0
SHORT_TERM_SEC = 3.0


def _filters(sr: int) -> list[tuple[list[float], list[float]]]:
    """The two filters of the standard, which lists them for 48 kHz only, worked out for any rate."""
    k = np.tan(np.pi * 1681.974450955533 / sr)
    q, high = 0.7071752369554196, 10 ** (3.999843853973347 / 20)
    middle = high**0.4996667741545416
    a0 = 1 + k / q + k * k
    shelf = ([(high + middle * k / q + k * k) / a0, 2 * (k * k - high) / a0, (high - middle * k / q + k * k) / a0],
             [1.0, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0])
    k, q = np.tan(np.pi * 38.13547087602444 / sr), 0.5003270373238773
    a0 = 1 + k / q + k * k
    return [shelf, ([1.0, -2.0, 1.0], [1.0, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0])]


def _block_power(y: np.ndarray, sr: int, seconds: float) -> np.ndarray:
    for b, a in _filters(sr):
        y = lfilter(b, a, y)
    size, hop = round(seconds * sr), round(BLOCK_SEC / OVERLAP * sr)
    total = np.concatenate([[0.0], np.cumsum(y.astype(np.float64) ** 2)])
    starts = np.arange(0, max(1, len(y) - size + 1), hop)
    return (total[np.minimum(starts + size, len(y))] - total[starts]) / size


def _lufs(power: np.ndarray | float) -> np.ndarray:
    return -0.691 + 10 * np.log10(np.asarray(power) + 1e-12)


def loudness(y: np.ndarray, sr: int) -> float:
    """Integrated loudness. Silence gives -70."""
    power = _block_power(y, sr, BLOCK_SEC)
    loud = power[_lufs(power) > SILENCE_LUFS]
    if not len(loud):
        return SILENCE_LUFS
    return float(_lufs(loud[_lufs(loud) > _lufs(loud.mean()) + RELATIVE_GATE].mean()))


def loudness_range(y: np.ndarray, sr: int) -> float:
    """Difference between loud and quiet passages in LU (EBU Tech 3342): the 95th minus the 10th percentile."""
    power = _block_power(y, sr, SHORT_TERM_SEC)
    loud = power[_lufs(power) > SILENCE_LUFS]
    if not len(loud):
        return 0.0
    low, high = np.percentile(_lufs(loud)[_lufs(loud) > _lufs(loud.mean()) - 20], [10, 95])
    return float(high - low)


def crest_factor(y: np.ndarray) -> float:
    """How far the peaks stand above the average level, in dB. Compression and limiting make it smaller."""
    return float(20 * np.log10((np.abs(y).max() + 1e-9) / (np.sqrt(np.mean(y.astype(np.float64) ** 2)) + 1e-9)))
