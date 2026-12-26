"""Compares a suspect file with its original and estimates what was changed.

Usage:  python compare.py original.wav suspect.wav

Signal processing only, no trained model: find the pitch shift, undo it, line the two recordings up in
time (alignment.py), then compare the matching moments."""

import argparse
import json
from dataclasses import asdict, dataclass

import librosa
import numpy as np
from scipy.ndimage import gaussian_filter1d, uniform_filter1d

from alignment import Alignment, find_tempo, line_up, similarity

SR = 22050
HOP = 512
FPS = SR / HOP
BINS_PER_SEMITONE = 5
N_BINS = 7 * 12 * BINS_PER_SEMITONE  # seven octaves from C1
MAX_SEMITONES = 8  # a speed ratio of 0.67 is a shift of 6.9
PATCH_SEC = 1.0
DIFFERENT_BELOW = 0.45  # share of the sound both have in common; see tests and EXPERIMENTS.md
EDGE_SEC, EDGE_BELOW = 0.25, 0.6  # finer look for where a replaced part starts and ends
MIN_DIFFERENT_SEC = 1.0
MIN_CUT_SEC = 0.3
BANDS = np.array([60, 120, 250, 500, 1000, 2000, 4000, 8000])  # centres of the EQ curve in Hz


@dataclass(frozen=True)
class Cut:
    at: float  # seconds in the suspect
    missing: float  # seconds of the original left out here; below 0: the suspect is that much longer


@dataclass(frozen=True)
class Comparison:
    tempo_ratio: float  # > 1: the suspect is faster
    pitch_semitones: float
    gain_db: float
    eq_db: dict[int, float]  # band centre in Hz -> change relative to the overall gain
    dynamics_ratio: float  # < 1: loud and quiet parts are closer together, as after compression
    different: list[tuple[float, float]]  # seconds in the suspect that do not match the original
    cuts: list[Cut]
    similarity: float


def load(path: str) -> np.ndarray:
    return librosa.load(path, sr=SR, mono=True)[0]


def _log_spectrum(y: np.ndarray) -> np.ndarray:
    """(frames, bins) in dB with evenly spaced semitones, so a pitch shift is a sideways move."""
    c = np.abs(librosa.cqt(y, sr=SR, hop_length=HOP, n_bins=N_BINS, bins_per_octave=12 * BINS_PER_SEMITONE,
                           tuning=0.0, filter_scale=0.8))
    return librosa.amplitude_to_db(c, ref=1.0, amin=1e-5).T


def _peaks_only(spectrum: np.ndarray) -> np.ndarray:
    """Removes the overall tone colour, so EQ does not disturb the pitch and time estimates."""
    return np.maximum(spectrum - gaussian_filter1d(spectrum, 12 * BINS_PER_SEMITONE / 4, axis=-1), 0)


def _parabola(values: np.ndarray, i: int) -> float:
    if not 0 < i < len(values) - 1:
        return 0.0
    a, b, c = values[i - 1:i + 2]
    return float(0.5 * (a - c) / (a - 2 * b + c)) if a - 2 * b + c else 0.0


def _shift_bins(x: np.ndarray, bins: int) -> np.ndarray:
    out = np.zeros_like(x)
    if bins >= 0:
        out[..., bins:] = x[..., :x.shape[-1] - bins]
    else:
        out[..., :bins] = x[..., -bins:]
    return out


def pitch_candidates(original: np.ndarray, suspect: np.ndarray, count: int = 3) -> list[float]:
    """Sideways moves of the average spectrum that fit best, in bins."""
    a, b = original.mean(axis=0), suspect.mean(axis=0)
    limit = MAX_SEMITONES * BINS_PER_SEMITONE
    lags = np.arange(-limit, limit + 1)
    fit = np.array([np.corrcoef(_shift_bins(a, k)[limit:-limit], b[limit:-limit])[0, 1] for k in lags])
    peaks = [i for i in range(1, len(fit) - 1) if fit[i] >= fit[i - 1] and fit[i] >= fit[i + 1]] or [int(fit.argmax())]
    peaks.sort(key=lambda i: -fit[i])
    return [float(lags[i] + _parabola(fit, i)) for i in peaks[:count]]


def _band_levels(y: np.ndarray, pitch: float = 0.0) -> np.ndarray:
    """(frames, bands) in dB. `pitch` moves the bands along with a pitch shift."""
    power = np.abs(librosa.stft(y, n_fft=2048, hop_length=HOP)) ** 2
    hz = librosa.fft_frequencies(sr=SR, n_fft=2048)
    centres = BANDS * 2 ** (pitch / 12)
    rows = [power[(hz >= c / 2**0.5) & (hz < min(c * 2**0.5, SR / 2))].sum(axis=0) for c in centres]
    return 10 * np.log10(np.array(rows).T + 1e-10)


def _loudness(y: np.ndarray) -> np.ndarray:
    return librosa.amplitude_to_db(librosa.feature.rms(y=y, frame_length=2048, hop_length=HOP)[0], amin=1e-5, ref=1.0)


def _in_common(x: np.ndarray, y: np.ndarray, frames: int) -> np.ndarray:
    """How much of one sound is also in the other, whichever way round it is more. An added or a missing
    stem leaves the rest in common, a replaced part does not."""
    both, all_x, all_y = (uniform_filter1d(z.sum(axis=1), frames) for z in (np.minimum(x, y), x, y))
    return both / (np.minimum(all_x, all_y) + 1e-9)


def _grow(core: np.ndarray, allowed: np.ndarray) -> np.ndarray:
    """Extends every marked stretch over its allowed neighbours."""
    edges = np.flatnonzero(np.diff(np.concatenate([[0], (core | allowed).astype(int), [0]])))
    out = core.copy()
    for start, end in zip(edges[::2], edges[1::2], strict=True):
        if core[start:end].any():
            out[start:end] = True
    return out


def _spans(different: np.ndarray) -> list[tuple[float, float]]:
    edges = np.flatnonzero(np.diff(np.concatenate([[0], different.astype(int), [0]])))
    spans = [(a / FPS, b / FPS) for a, b in zip(edges[::2], edges[1::2], strict=True)]
    return [(round(float(a), 2), round(float(b), 2)) for a, b in spans if b - a >= MIN_DIFFERENT_SEC]


def _cuts(alignment: Alignment, original_frames: int, suspect_frames: int) -> list[Cut]:
    """Compares how far both files move on between two pieces, and at the start and the end."""
    ratio, pieces = alignment.ratio, alignment.pieces
    if not pieces:
        return []
    ends = [(0, 0.0), *((p.end, ratio * p.end + p.offset) for p in pieces)]
    starts = [*((p.start, ratio * p.start + p.offset) for p in pieces), (suspect_frames, float(original_frames))]
    cuts = [Cut(round(float(here) / FPS, 2), round(float(there_next - there - ratio * (here_next - here)) / FPS, 2))
            for (here, there), (here_next, there_next) in zip(ends, starts, strict=True)]
    return [c for c in cuts if abs(c.missing) >= MIN_CUT_SEC]


def compare_aligned(original: np.ndarray, suspect: np.ndarray) -> tuple[Comparison, Alignment]:
    a, b = _peaks_only(_log_spectrum(original)), _peaks_only(_log_spectrum(suspect))
    tries = []
    for bins in pitch_candidates(a, b):
        moved = _shift_bins(a, round(bins))
        similar = similarity(moved, b)
        ratio, fit = find_tempo(similar)
        tries.append((fit, bins, moved, similar, ratio))
    _, bins, moved, similar, ratio = max(tries, key=lambda t: t[0])
    alignment = line_up(moved, b, similar, ratio)
    ratio = alignment.ratio
    pitch = bins / BINS_PER_SEMITONE

    # matching moments: frame i of the suspect is frame `where[i]` of the original
    positions = alignment.positions(len(b))
    inside = (positions >= 0) & (positions <= len(a) - 1)
    where = np.where(inside, np.round(positions), 0).astype(int)
    window = int(PATCH_SEC * FPS)
    x, y = moved[where], b
    similar = uniform_filter1d((x * y).sum(axis=1), window) / np.sqrt(
        uniform_filter1d((x**2).sum(axis=1), window) * uniform_filter1d((y**2).sum(axis=1), window) + 1e-9)
    loud_b = _loudness(suspect)
    quiet = uniform_filter1d(loud_b, window) < loud_b.max() - 50
    replaced = _in_common(x, y, window) < DIFFERENT_BELOW
    replaced = _grow(replaced, _in_common(x, y, int(EDGE_SEC * FPS)) < EDGE_BELOW)
    different = (replaced | ~inside) & ~quiet
    use = inside & ~different & (loud_b > loud_b.max() - 40)
    if use.sum() < FPS:
        use = inside if inside.any() else np.ones(len(b), dtype=bool)

    # per frequency band, so that EQ is not mistaken for a volume or dynamics change
    bands_a, bands_b = _band_levels(original)[where[use]], _band_levels(suspect, pitch)[use]
    change = np.median(bands_b - bands_a, axis=0)
    gain = float(np.median(change))
    spread_a, spread_b = (np.subtract(*np.percentile(uniform_filter1d(x, 9, axis=0), [95, 20], axis=0))
                          for x in (bands_a, bands_b))
    result = Comparison(
        tempo_ratio=round(ratio, 4), pitch_semitones=round(pitch, 2), gain_db=round(gain, 2),
        eq_db={int(hz): round(float(c - gain), 1) for hz, c in zip(BANDS, change, strict=True)},
        dynamics_ratio=round(float(np.median(spread_b / (spread_a + 1e-9))), 3),
        different=_spans(different), cuts=_cuts(alignment, len(a), len(b)),
        similarity=round(float(np.median(similar[inside])) if inside.any() else 0.0, 3))
    return result, alignment


def compare(original: np.ndarray, suspect: np.ndarray) -> Comparison:
    return compare_aligned(original, suspect)[0]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("original")
    ap.add_argument("suspect")
    a = ap.parse_args()
    print(json.dumps(asdict(compare(load(a.original), load(a.suspect))), indent=2))


if __name__ == "__main__":
    main()
