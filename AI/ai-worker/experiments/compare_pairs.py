"""Tests the two-file comparison on pairs with known edits, made from the 50 test songs.

Usage:  python -m experiments.compare_pairs

The original is a 30 s excerpt, the suspect the edited middle 24 s of it, so the start does not match either."""

import csv
import random
import time
from collections import defaultdict
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from compare import BANDS, compare
from edits import HELD_OUT_TOOL, SOURCE_SR, Step, apply_steps, to_model_rate
from experiments.build_testsets import excerpt
from experiments.paths import JOBS, RESULTS, SOURCES
from model import SR

TRIM_SEC = 3
Row = dict[str, object]
CONDITIONS: dict[str, list[Step]] = {
    "unedited": [],
    "mp3 128": [Step("mp3", 128)],
    **{f"stretch {r}": [Step("time_stretch", r, HELD_OUT_TOOL)] for r in (0.67, 0.9, 0.99, 1.01, 1.1, 1.5)},
    **{f"pitch {s}": [Step("pitch_shift", s, HELD_OUT_TOOL)] for s in (-6, -1, -0.25, 0.25, 1, 6)},
    **{f"speed {f}": [Step("resample", f, HELD_OUT_TOOL)] for f in (0.67, 0.9, 0.99, 1.01, 1.1, 1.5)},
    "stretch 0.8 + pitch -3": [Step("time_stretch", 0.8, HELD_OUT_TOOL), Step("pitch_shift", -3, HELD_OUT_TOOL)],
    "stretch 1.25 + pitch 3": [Step("time_stretch", 1.25, HELD_OUT_TOOL), Step("pitch_shift", 3, HELD_OUT_TOOL)],
    **{name: [Step("mix", name)] for name in ("gain_down", "eq_bass", "eq_treble", "eq_mid", "compression")},
    "reverb 0.7": [Step("reverb", 0.7)],
}
# True gain of each EQ at the band centres, relative to its median band; measured on noise in `true_eq`
SPLICE = "replaced part"


def true_values(steps: list[Step]) -> tuple[float, float, float]:
    tempo, pitch, gain = 1.0, 0.0, 0.0
    for s in steps:
        if s.kind in ("time_stretch", "resample"):
            tempo *= float(s.amount)
        if s.kind == "pitch_shift":
            pitch += float(s.amount)
        if s.kind == "resample":
            pitch += 12 * float(np.log2(float(s.amount)))
        if s.amount == "gain_down":
            gain = -6.0
    return tempo, pitch, gain


def true_eq(steps: list[Step]) -> np.ndarray:
    """The EQ curve of the effect itself, measured on noise."""
    noise = 0.05 * np.random.default_rng(0).standard_normal(20 * SOURCE_SR).astype(np.float32)
    power = [np.abs(np.fft.rfft(x)) ** 2 for x in (noise, apply_steps(noise, SOURCE_SR, steps))]
    hz = np.fft.rfftfreq(len(noise), 1 / SOURCE_SR)
    curve = np.array([10 * np.log10(power[1][m].sum() / power[0][m].sum())
                      for m in ((hz >= b / 2**0.5) & (hz < b * 2**0.5) for b in BANDS)])
    return curve - np.median(curve)


def compare_song(path: Path) -> list[Row]:
    y = excerpt(path)
    original = to_model_rate(y)
    middle = y[TRIM_SEC * SOURCE_SR:-TRIM_SEC * SOURCE_SR]
    rows: list[Row] = []
    for name, steps in CONDITIONS.items():
        suspect = to_model_rate(apply_steps(middle, SOURCE_SR, steps))
        started = time.perf_counter()
        r = compare(original, suspect)
        seconds = time.perf_counter() - started
        tempo, pitch, gain = true_values(steps)
        eq = np.array(list(r.eq_db.values()))
        marked = sum(b - a for a, b in r.different)
        rows.append({"song": path.stem, "condition": name, "true_tempo": round(tempo, 4), "tempo": r.tempo_ratio,
                     "true_pitch": round(pitch, 3), "pitch": r.pitch_semitones, "true_gain": gain, "gain": r.gain_db,
                     "eq_error": round(float(np.abs(eq - true_eq(steps)).mean()), 2) if name.startswith("eq") else "",
                     "dynamics": r.dynamics_ratio, "similarity": r.similarity,
                     "marked_share": round(marked / (len(suspect) / SR), 4), "found_share": "", "seconds": round(seconds, 2)})
    rows.append(splice(path, original, middle))
    return rows


def splice(path: Path, original: np.ndarray, middle: np.ndarray) -> Row:
    """Five seconds are replaced by another song."""
    songs = sorted(path.parent.glob("*.wav"))
    other = excerpt(songs[(songs.index(path) + 1) % len(songs)])
    start, length = random.Random(path.stem).randint(2, len(middle) // SOURCE_SR - 7), 5
    suspect = middle.copy()
    cut = slice(start * SOURCE_SR, (start + length) * SOURCE_SR)
    suspect[cut] = other[:length * SOURCE_SR]
    r = compare(original, to_model_rate(suspect))
    inside = sum(max(0.0, min(b, start + length) - max(a, start)) for a, b in r.different)
    marked = sum(b - a for a, b in r.different)
    return {"song": path.stem, "condition": SPLICE, "true_tempo": 1.0, "tempo": r.tempo_ratio, "true_pitch": 0.0,
            "pitch": r.pitch_semitones, "true_gain": 0.0, "gain": r.gain_db, "eq_error": "", "dynamics": r.dynamics_ratio,
            "similarity": r.similarity, "marked_share": round((marked - inside) / (len(suspect) / SOURCE_SR), 4),
            "found_share": round(inside / length, 4), "seconds": ""}


def summarise(rows: list[Row]) -> list[Row]:
    groups: dict[str, list[Row]] = defaultdict(list)
    for row in rows:
        groups[str(row["condition"])].append(row)
    mean: Callable[[list[float]], float] = lambda v: round(float(np.mean(v)), 4)
    out = []
    for name, g in groups.items():
        tempo_errors = [100 * abs(float(str(r["tempo"])) / float(str(r["true_tempo"])) - 1) for r in g]
        pitch_errors = [abs(float(str(r["pitch"])) - float(str(r["true_pitch"]))) for r in g]
        out.append({"condition": name, "pairs": len(g), "tempo_error_percent": mean(tempo_errors),
                    "tempo_error_median": round(float(np.median(tempo_errors)), 4),
                    "pitch_error_semitones": mean(pitch_errors), "pitch_error_median": round(float(np.median(pitch_errors)), 4),
                    "gain_error_db": mean([abs(float(str(r["gain"])) - float(str(r["true_gain"]))) for r in g]),
                    "eq_error_db": mean([float(str(r["eq_error"])) for r in g]) if g[0]["eq_error"] != "" else "",
                    "dynamics_ratio": mean([float(str(r["dynamics"])) for r in g]),
                    "wrongly_marked_share": mean([float(str(r["marked_share"])) for r in g]),
                    "found_share": mean([float(str(r["found_share"])) for r in g]) if g[0]["found_share"] != "" else ""})
    return out


def main() -> None:
    with ProcessPoolExecutor(JOBS) as pool:
        rows = [r for song in pool.map(compare_song, sorted((SOURCES / "test").glob("*.wav"))) for r in song]
    for name, table in (("compare_pairs", rows), ("compare_summary", summarise(rows))):
        with (RESULTS / f"{name}.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, table[0].keys())
            writer.writeheader()
            writer.writerows(table)
    for r in summarise(rows):
        print(" ".join(f"{v!s:>10}" if i else f"{v!s:24}" for i, v in enumerate(r.values())))


if __name__ == "__main__":
    main()
