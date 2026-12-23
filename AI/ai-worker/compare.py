"""Compares a suspect file with its original and estimates what was changed.

Usage:  python compare.py original.wav suspect.wav

Signal processing only, no trained model: find the pitch shift, undo it, line the two recordings up in
time, then compare the matching moments."""

import argparse
import json
from dataclasses import asdict, dataclass

import librosa
import numba
import numpy as np
from scipy.ndimage import gaussian_filter1d, uniform_filter1d

SR = 22050
HOP = 512
FPS = SR / HOP
BINS_PER_SEMITONE = 5
N_BINS = 7 * 12 * BINS_PER_SEMITONE  # seven octaves from C1
MAX_SEMITONES = 8  # a speed ratio of 0.67 is a shift of 6.9
PATCH_SEC = 1.0
DIFFERENT_BELOW = 0.6  # similarity of matching moments; see tests and EXPERIMENTS.md
MIN_DIFFERENT_SEC = 1.0
BANDS = np.array([60, 120, 250, 500, 1000, 2000, 4000, 8000])  # centres of the EQ curve in Hz


@dataclass(frozen=True)
class Comparison:
    tempo_ratio: float  # > 1: the suspect is faster
    pitch_semitones: float
    gain_db: float
    eq_db: dict[int, float]  # band centre in Hz -> change relative to the overall gain
    dynamics_ratio: float  # < 1: loud and quiet parts are closer together, as after compression
    different: list[tuple[float, float]]  # seconds in the suspect that do not match the original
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


def _pool(x: np.ndarray, size: int) -> np.ndarray:
    n = max(1, len(x) // size)
    return x[:n * size].reshape(n, size, -1).mean(axis=1) if len(x) >= size else x.mean(axis=0, keepdims=True)


def _unit(x: np.ndarray) -> np.ndarray:
    return x / (np.linalg.norm(x, axis=1, keepdims=True) + 1e-9)


@numba.njit(cache=True)
def _warp(cost: np.ndarray) -> np.ndarray:
    """Cheapest path of (suspect, original) steps. The slope stays between one half and two, the ends in the
    original are free, and every suspect frame costs the same however fast the path moves."""
    rows, cols = cost.shape
    total = np.full((rows, cols), np.inf)
    came = np.zeros((rows, cols), dtype=np.int8)
    total[0] = cost[0]
    moves = ((1, 1, 1.0), (1, 2, 1.0), (2, 1, 2.0))
    for i in range(1, rows):
        for j in range(cols):
            for k in range(3):
                di, dj, weight = moves[k]
                if i >= di and j >= dj:
                    value = total[i - di, j - dj] + weight * cost[i, j]
                    if value < total[i, j]:
                        total[i, j], came[i, j] = value, k
    i, j = rows - 1, int(np.argmin(total[rows - 1]))
    path = [(i, j)]
    while i > 0:
        di, dj, _ = moves[came[i, j]]
        i, j = i - di, j - dj
        path.append((i, j))
    return np.array(path[::-1])


def align(original: np.ndarray, suspect: np.ndarray, step: int = 4) -> tuple[np.ndarray, float]:
    """Matching frames (original, suspect) by dynamic time warping. The suspect may be a part of the original."""
    a, b = _unit(_pool(original, step)), _unit(_pool(suspect, step))
    if len(b) > len(a) * 1.9:
        raise ValueError("The suspect is much longer than the original.")
    cost = (1 - b @ a.T).astype(np.float64)
    path = _warp(cost)
    return path[:, ::-1] * step + step // 2, float(cost[path[:, 0], path[:, 1]].mean())


def tempo_from_path(path: np.ndarray) -> tuple[float, float]:
    """A straight line through the matching frames that ignores outliers: original = ratio * suspect + offset."""
    x, y = path[:, 1].astype(float), path[:, 0].astype(float)
    keep = np.ones(len(x), dtype=bool)
    slope, offset = 1.0, 0.0
    for _ in range(8):
        slope, offset = np.polyfit(x[keep], y[keep], 1)
        error = np.abs(y - slope * x - offset)
        keep = error <= max(3.0, 2.5 * float(np.median(error)))
    return float(slope), float(offset)


def _refine_tempo(a: np.ndarray, b: np.ndarray, slope: float, offset: float) -> tuple[float, float]:
    """Finds the line that makes the note onsets of both files coincide best."""
    onset_a = np.maximum(np.diff(a, axis=0, prepend=a[:1]), 0).mean(axis=1)
    onset_b = np.maximum(np.diff(b, axis=0, prepend=b[:1]), 0).mean(axis=1)
    onset_a, onset_b = gaussian_filter1d(onset_a, 1.0), gaussian_filter1d(onset_b, 1.0)
    t = np.arange(len(b))
    half = max(1.0, len(b) / 2)
    frames = np.arange(len(a))

    def fit(start: float, end: float) -> float:
        where = start + (end - start) * t / (len(b) - 1)
        inside = (where >= 0) & (where <= len(a) - 1)
        if inside.sum() < half:
            return -1.0
        return float(np.corrcoef(np.interp(where[inside], frames, onset_a), onset_b[inside])[0, 1])

    start, end = offset, offset + slope * (len(b) - 1)
    for reach, step in ((8, 2.0), (2, 0.5), (0.5, 0.125)):
        moves = np.arange(-reach, reach + step / 2, step)
        _, start, end = max((fit(start + i, end + j), start + i, end + j) for i in moves for j in moves)
    return (end - start) / (len(b) - 1), start


def _band_levels(y: np.ndarray, pitch: float = 0.0) -> np.ndarray:
    """(frames, bands) in dB. `pitch` moves the bands along with a pitch shift."""
    power = np.abs(librosa.stft(y, n_fft=2048, hop_length=HOP)) ** 2
    hz = librosa.fft_frequencies(sr=SR, n_fft=2048)
    centres = BANDS * 2 ** (pitch / 12)
    rows = [power[(hz >= c / 2**0.5) & (hz < min(c * 2**0.5, SR / 2))].sum(axis=0) for c in centres]
    return 10 * np.log10(np.array(rows).T + 1e-10)


def _loudness(y: np.ndarray) -> np.ndarray:
    return librosa.amplitude_to_db(librosa.feature.rms(y=y, frame_length=2048, hop_length=HOP)[0], amin=1e-5, ref=1.0)


def _spans(different: np.ndarray) -> list[tuple[float, float]]:
    edges = np.flatnonzero(np.diff(np.concatenate([[0], different.astype(int), [0]])))
    spans = [(a / FPS, b / FPS) for a, b in zip(edges[::2], edges[1::2], strict=True)]
    return [(round(float(a), 2), round(float(b), 2)) for a, b in spans if b - a >= MIN_DIFFERENT_SEC]


def compare(original: np.ndarray, suspect: np.ndarray) -> Comparison:
    a, b = _peaks_only(_log_spectrum(original)), _peaks_only(_log_spectrum(suspect))
    tries = []
    for bins in pitch_candidates(a, b):
        moved = _shift_bins(a, round(bins))
        path, cost = align(moved, b)
        tries.append((cost, bins, moved, path))
    _, bins, moved, path = min(tries, key=lambda t: t[0])
    ratio, offset = _refine_tempo(moved, b, *tempo_from_path(path))
    pitch = bins / BINS_PER_SEMITONE

    # matching moments: frame i of the suspect is frame `where[i]` of the original
    where = np.round(offset + ratio * np.arange(len(b))).astype(int)
    inside = (where >= 0) & (where < len(a))
    window = int(PATCH_SEC * FPS)
    x, y = moved[where.clip(0, len(a) - 1)], b
    similar = uniform_filter1d((x * y).sum(axis=1), window) / np.sqrt(
        uniform_filter1d((x**2).sum(axis=1), window) * uniform_filter1d((y**2).sum(axis=1), window) + 1e-9)
    loud_b = _loudness(suspect)
    quiet = uniform_filter1d(loud_b, window) < loud_b.max() - 50
    different = ((similar < DIFFERENT_BELOW) | ~inside) & ~quiet
    use = inside & ~different & (loud_b > loud_b.max() - 40)
    if use.sum() < FPS:
        use = inside

    # per frequency band, so that EQ is not mistaken for a volume or dynamics change
    bands_a, bands_b = _band_levels(original)[where[use]], _band_levels(suspect, pitch)[use]
    change = np.median(bands_b - bands_a, axis=0)
    gain = float(np.median(change))
    spread_a, spread_b = (np.subtract(*np.percentile(uniform_filter1d(x, 9, axis=0), [95, 20], axis=0))
                          for x in (bands_a, bands_b))
    return Comparison(
        tempo_ratio=round(ratio, 4), pitch_semitones=round(pitch, 2), gain_db=round(gain, 2),
        eq_db={int(hz): round(float(c - gain), 1) for hz, c in zip(BANDS, change, strict=True)},
        dynamics_ratio=round(float(np.median(spread_b / (spread_a + 1e-9))), 3),
        different=_spans(different), similarity=round(float(np.median(similar[inside])) if inside.any() else 0.0, 3))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("original")
    ap.add_argument("suspect")
    a = ap.parse_args()
    print(json.dumps(asdict(compare(load(a.original), load(a.suspect))), indent=2))


if __name__ == "__main__":
    main()
