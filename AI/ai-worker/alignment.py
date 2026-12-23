"""Finds which moment of the original every moment of the suspect comes from.

The tempo is the same everywhere, but the suspect may jump: forwards where something was cut out, back where
something is repeated, and nowhere at all where a part was replaced."""

from dataclasses import dataclass
from itertools import pairwise

import numpy as np
from scipy.ndimage import gaussian_filter1d

POOL = 4  # frames averaged for the first, coarse alignment, about 0.1 s
CHUNK = 64  # pooled frames whose tempo is measured together, about 6 s
MAX_CHUNKS = 24  # spread over the song, so long songs do not take longer
RATIOS = np.geomspace(0.5, 2.0, 141)  # 1 % apart
SMOOTH = 11  # pooled frames, about 1 s
NO_MATCH = 0.3  # similarity below which a moment has no counterpart; see EXPERIMENTS.md
JUMP_COST = 15.0  # pooled frames of perfect similarity a jump has to win back
MIN_JUMP = 12  # frames, about 0.3 s; smaller jumps come from an inexact tempo


@dataclass(frozen=True)
class Piece:
    """Frames start to end of the suspect. Frame i is frame ratio * i + offset of the original."""

    start: int
    end: int
    offset: float


@dataclass(frozen=True)
class Alignment:
    ratio: float  # > 1: the suspect is faster
    pieces: list[Piece]

    def positions(self, frames: int) -> np.ndarray:
        """The frame of the original for every frame of the suspect, NaN where there is none."""
        where = np.full(frames, np.nan)
        for p in self.pieces:
            where[p.start:p.end] = self.ratio * np.arange(p.start, p.end) + p.offset
        return where


def similarity(original: np.ndarray, suspect: np.ndarray) -> np.ndarray:
    """How alike every pooled moment of the suspect (rows) is to every one of the original (columns)."""
    return _unit(_pool(suspect)) @ _unit(_pool(original)).T


def _pool(x: np.ndarray) -> np.ndarray:
    n = max(1, len(x) // POOL)
    return x[:n * POOL].reshape(n, POOL, -1).mean(axis=1) if len(x) >= POOL else x.mean(axis=0, keepdims=True)


def _unit(x: np.ndarray) -> np.ndarray:
    return x / (np.linalg.norm(x, axis=1, keepdims=True) + 1e-9)


def find_tempo(similar: np.ndarray) -> tuple[float, float]:
    """The speed ratio at which chunks of the suspect fit best anywhere in the original, and how well they fit."""
    rows, cols = similar.shape
    size = min(CHUNK, rows)
    starts = np.unique(np.linspace(0, rows - size, min(MAX_CHUNKS, max(1, 2 * rows // size - 1))).astype(int))
    padded = np.pad(similar, ((0, 0), (0, 2 * size)))

    def fit(ratio: float) -> float:
        total = np.zeros((len(starts), cols))
        for k in range(size):
            shift = round(ratio * k)
            total += padded[starts + k, shift:shift + cols]
        return float(total.max(axis=1).mean() / size)

    fits = np.array([fit(r) for r in RATIOS])
    best = int(fits.argmax())
    fine = RATIOS[best] * np.linspace(0.99, 1.01, 9)
    fine_fits = np.array([fit(r) for r in fine])
    top = fine[fine_fits >= fine_fits.max() - 1e-4]  # several fit equally well on this coarse grid
    return float(top.mean()), float(fine_fits.max())


def find_pieces(similar: np.ndarray, ratio: float) -> list[Piece]:
    """The best path that keeps to the tempo and pays for every jump (Viterbi)."""
    rows, cols = similar.shape
    lowest = -int(np.ceil(ratio * rows))
    offsets = np.arange(lowest, cols)
    where = np.round(ratio * np.arange(rows)).astype(int)[:, None] + offsets[None]
    inside = (where >= 0) & (where < cols)
    along = np.where(inside, np.take_along_axis(similar, where.clip(0, cols - 1), axis=1), -1.0)
    kernel = np.cumsum(np.pad(along, ((SMOOTH // 2 + 1, SMOOTH // 2), (0, 0)), mode="edge"), axis=0)
    gain = (kernel[SMOOTH:] - kernel[:-SMOOTH]) / SMOOTH - NO_MATCH
    gain = np.where(inside, gain, -1.0)
    gain = np.concatenate([gain, np.zeros((rows, 1))], axis=1)  # the last state: no counterpart

    # a suspect that starts or ends elsewhere than the original has jumped too
    near = MIN_JUMP / POOL
    far_start = np.append(np.abs(offsets) > near, True)
    far_end = np.append(np.abs(ratio * rows + offsets - cols) > near, True)
    total = gain[0] - JUMP_COST * far_start
    came = np.zeros(gain.shape, dtype=np.int32)
    here = np.arange(gain.shape[1])
    for i in range(1, rows):
        best = int(total.argmax())
        jump = total[best] - JUMP_COST > total
        came[i] = np.where(jump, best, here)
        total = np.where(jump, total[best] - JUMP_COST, total) + gain[i]
    state = int((total - JUMP_COST * far_end).argmax())
    states = np.empty(rows, dtype=int)
    for i in range(rows - 1, -1, -1):
        states[i] = state
        state = came[i, state]

    edges = np.concatenate([[0], np.flatnonzero(np.diff(states)) + 1, [rows]])
    return [Piece(int(a), int(b), float(offsets[states[a]])) for a, b in pairwise(edges)
            if states[a] < len(offsets)]


def _onsets(x: np.ndarray) -> np.ndarray:
    return gaussian_filter1d(np.maximum(np.diff(x, axis=0, prepend=x[:1]), 0).mean(axis=1), 1.0)


def _refine(onsets_a: np.ndarray, onsets_b: np.ndarray, start: float, end: float,
            keep_ratio: bool) -> tuple[float, float]:
    """Moves the ends of a line until the note onsets of both files coincide best."""
    t = np.linspace(0, 1, len(onsets_b))
    frames = np.arange(len(onsets_a))

    def fit(first: float, last: float) -> float:
        where = first + (last - first) * t
        inside = (where >= 0) & (where <= len(onsets_a) - 1)
        if inside.sum() < max(3, len(t) / 2):
            return -1.0
        there, here = np.interp(where[inside], frames, onsets_a), onsets_b[inside]
        return float(np.corrcoef(there, here)[0, 1]) if there.std() * here.std() > 0 else -1.0

    for reach, step in ((8, 2.0), (2, 0.5), (0.5, 0.125)):
        moves = np.arange(-reach, reach + step / 2, step)
        ways = [(i, i) for i in moves] if keep_ratio else [(i, j) for i in moves for j in moves]
        _, start, end = max((fit(start + i, end + j), start + i, end + j) for i, j in ways)
    return start, end


def _without_detours(groups: list[list[Piece]], start: float, end: float) -> list[list[Piece]]:
    """A jump that is undone by the next one is a replaced part, not two cuts. The neighbour takes it over.

    `start` and `end` are the offsets at which both files begin and end together."""
    out = list(groups)
    i = 0
    while i < len(out) and len(out) > 1:
        before = out[i - 1][-1].offset if i else start
        after = out[i + 1][0].offset if i + 1 < len(out) else end
        if abs(before - after) * POOL >= MIN_JUMP:
            i += 1
            continue
        first, last = out[i][0].start, out[i][-1].end
        if i + 1 < len(out):
            out[i + 1] = [Piece(first, last, after), *out[i + 1]]
        else:
            out[i - 1] = [*out[i - 1], Piece(first, last, before)]
        del out[i]
    return out


def line_up(original: np.ndarray, suspect: np.ndarray, similar: np.ndarray, ratio: float) -> Alignment:
    """Joins the coarse pieces between real jumps and makes tempo and offsets exact."""
    groups: list[list[Piece]] = []
    for piece in find_pieces(similar, ratio):
        near = groups and abs(piece.offset - groups[-1][-1].offset) * POOL < MIN_JUMP
        if near:
            groups[-1].append(piece)
        else:
            groups.append([piece])
    if not groups:
        return Alignment(ratio, [])
    groups = _without_detours(groups, 0.0, similar.shape[1] - ratio * similar.shape[0])
    onsets_a, onsets_b = _onsets(original), _onsets(suspect)
    middle = (POOL - 1) / 2  # of a pooled frame

    def line(group: list[Piece]) -> tuple[int, int, float, float]:
        """First and last frame in the suspect, and the matching ones in the original."""
        start, end = group[0].start * POOL, group[-1].end * POOL
        end = len(suspect) if end > len(suspect) - 2 * POOL else end
        x = np.concatenate([np.arange(p.start, p.end) for p in group]) * POOL + middle
        y = np.concatenate([ratio * np.arange(p.start, p.end) + p.offset for p in group]) * POOL + middle
        slope, offset = np.polyfit(x, y, 1) if len(x) > 2 else (ratio, float(y[0] - ratio * x[0]))
        return start, end, slope * start + offset, slope * (end - 1) + offset

    # the longest piece gives the tempo, the others only move
    longest = max(groups, key=lambda g: g[-1].end - g[0].start)
    start, end, first, last = line(longest)
    first, last = _refine(onsets_a, onsets_b[start:end], first, last, keep_ratio=False)
    exact = (last - first) / max(1, end - 1 - start)
    pieces = []
    for group in groups:
        start, end, there, last_there = line(group)
        if group is longest:
            there = first
        else:
            centre = (there + last_there) / 2 - exact * (end - 1 - start) / 2
            there, _ = _refine(onsets_a, onsets_b[start:end], centre, centre + exact * (end - 1 - start), keep_ratio=True)
        pieces.append(Piece(start, end, there - exact * start))
    return Alignment(float(exact), pieces)
