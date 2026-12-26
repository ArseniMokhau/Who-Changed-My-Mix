"""Measures what happened to the mix and to each stem between two versions that are already lined up.

Every sound becomes a table of levels: one row per moment, one column per semitone from 55 Hz to 16 kHz. The
difference of two tables then shows a volume change (the same everywhere), an equaliser (the same at all times,
but not at all pitches), compression (depends on how loud the moment is) and reverb (fills the quiet moments
after loud ones)."""

from dataclasses import dataclass

import librosa
import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d

SR = 44100
HOP = 1024
N_FFT = 4096
FPS = SR / HOP  # the same as in compare.py, so frames can be used for both
SEMITONES = 55 * 2 ** (np.arange(99) / 12)  # band centres in Hz
FLOOR = 1e-7
SECOND, AROUND = round(FPS), round(3 * FPS)
EDGE_SEC = 0.7  # left out around cuts and replaced parts
AUDIBLE_DB = 55  # quieter than the loudest part of the sound by this much no longer counts
ABSENT_DB = -40.0  # a stem's level against the mix is not followed further down


@dataclass(frozen=True)
class Change:
    """How one sound, the mix or a stem, differs between two versions."""

    level_db: float  # energy
    gain_db: float  # middle of the tone curve
    tone_db: np.ndarray  # change per semitone on top of the gain, smoothed
    weight: np.ndarray  # how much sound there is in each semitone
    eq_db: float  # size of the tone curve
    unexplained_db: float  # what gain and tone curve do not explain
    squeeze: float  # below 0: loud moments were turned down, as by a compressor
    squeeze_fit: float  # how consistently (correlation)
    fill_db: float  # how much quiet moments after loud ones were filled, as by reverb


def _weights() -> np.ndarray:
    hz = librosa.fft_frequencies(sr=SR, n_fft=N_FFT)
    half = 2 ** (1 / 24)
    table = np.array([(hz >= c / half) & (hz < c * half) for c in SEMITONES], dtype=float)
    for row, centre in zip(table, SEMITONES, strict=True):
        if not row.any():  # low semitones are narrower than the resolution
            row[np.argmin(np.abs(hz - centre))] = 1
    return table


def levels(y: np.ndarray) -> np.ndarray:
    """(frames, semitones) in dB."""
    power = np.abs(librosa.stft(y, n_fft=N_FFT, hop_length=HOP)) ** 2
    return 10 * np.log10(power.T @ _weights().T + FLOOR)


def _shift(table: np.ndarray, semitones: float) -> np.ndarray:
    columns = np.arange(table.shape[1]) - semitones
    low = np.floor(columns).astype(int)
    part = columns - low
    last = table.shape[1] - 1
    return table[:, low.clip(0, last)] * (1 - part) + table[:, (low + 1).clip(0, last)] * part


def match(original: np.ndarray, suspect: np.ndarray, positions: np.ndarray,
          semitones: float) -> tuple[np.ndarray, np.ndarray]:
    """The matching moments of both tables, with the pitch shift undone. `positions` is NaN where nothing matches."""
    positions = positions[:len(suspect)]
    use = (positions >= 0) & (positions <= len(original) - 1)
    there = positions[use]
    low = np.floor(there).astype(int).clip(0, len(original) - 2)
    part = (there - low)[:, None]
    power = (1 - part) * 10 ** (original[low] / 10) + part * 10 ** (original[low + 1] / 10)
    return _shift(10 * np.log10(power), semitones), suspect[:len(positions)][use]


def total(table: np.ndarray) -> np.ndarray:
    """Level of every moment."""
    return 10 * np.log10((10 ** (table / 10)).sum(axis=1))


def energy(table: np.ndarray) -> float:
    return float(10 * np.log10((10 ** (table / 10)).sum(axis=1).mean()))


def _weighted_median(values: np.ndarray, weights: np.ndarray) -> float:
    order = np.argsort(values)
    running = np.cumsum(weights[order])
    return float(values[order][np.searchsorted(running, running[-1] / 2)])


def measure(a: np.ndarray, b: np.ndarray) -> Change:
    """`a` and `b` are matching moments of the original and the suspect."""
    level_db = energy(b) - energy(a)
    loud_a, loud_b = total(a), total(b)
    use = loud_a > np.percentile(loud_a, 95) - 30
    if use.sum() < SECOND:
        use = np.ones(len(a), dtype=bool)
    a, b, loud_a, loud_b = a[use], b[use], loud_a[use], loud_b[use]
    difference, louder = b - a, np.maximum(a, b)
    weight = (np.clip(louder - (louder.max() - AUDIBLE_DB), 0, None) / AUDIBLE_DB) ** 2 + 1e-9

    curve = np.array([_weighted_median(d, w) for d, w in zip(difference.T, weight.T, strict=True)])
    per_semitone = weight.sum(axis=0)
    gain = _weighted_median(curve, per_semitone)
    around = np.ones(5)
    tone = np.convolve(curve * per_semitone, around, "same") / np.convolve(per_semitone, around, "same") - gain

    # compression: does the change of a moment depend on how loud it is compared with the seconds around it?
    loudness = loud_a - uniform_filter1d(loud_a, AROUND)
    change = loud_b - loud_a
    change -= uniform_filter1d(change, AROUND)
    squeeze = float((loudness * change).sum() / ((loudness**2).sum() + 1e-9))
    fit = float(np.corrcoef(loudness, change)[0, 1]) if loudness.std() * change.std() > 1e-6 else 0.0

    rest = difference - curve
    just_before = maximum_filter1d(a, SECOND // 2, axis=0, origin=SECOND // 4 - 1)
    fading = (just_before - a > 12) & (louder > louder.max() - 60)
    return Change(level_db, gain, tone, per_semitone,
                  eq_db=float(np.sqrt(np.average(tone**2, weights=per_semitone))),
                  unexplained_db=float(np.average(np.abs(rest), weights=weight)),
                  squeeze=squeeze, squeeze_fit=fit, fill_db=float(rest[fading].mean()) if fading.sum() > 50 else 0.0)


def usable(positions: np.ndarray, different: list[tuple[float, float]], cuts: list[float]) -> np.ndarray:
    """Takes out the moments around replaced parts and cuts, where two different sounds would be compared."""
    seconds = np.arange(len(positions)) / FPS
    out = positions.copy()
    for start, end in [*different, *((c, c) for c in cuts)]:
        out[(seconds > start - EDGE_SEC) & (seconds < end + EDGE_SEC)] = np.nan
    return out
