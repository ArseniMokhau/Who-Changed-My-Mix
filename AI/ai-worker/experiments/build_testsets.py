"""Builds the test sets from the 50 MUSDB18 test songs and lists every file in testsets.csv.

Usage:  python -m experiments.build_testsets

Each test file is one 30 s excerpt with one condition applied. The excerpt position is drawn from the
seed and the song name, so every condition of a song uses the same excerpt."""

import csv
import json
import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from scipy.signal import fftconvolve

from edits import (
    HELD_OUT_TOOL,
    MIXES,
    SOURCE_SR,
    TRAIN_TOOLS,
    Step,
    apply_steps,
    ffmpeg_to_model_rate,
    to_model_rate,
)
from experiments.paths import JOBS, RESULTS, ROOMS, SOURCES, TESTSETS
from model import EDITS, SR

SEED = 2026
EXCERPT_SEC = 30.0
RATES = (0.8, 0.9, 1.1, 1.25)
SEMITONES = (-3, -1, 1, 3)
STRENGTH_RATES = (0.67, 0.75, 0.85, 0.9, 0.95, 0.97, 0.98, 0.99, 1.01, 1.02, 1.03, 1.05, 1.1, 1.15, 1.25, 1.5)
STRENGTH_SEMITONES = (-6, -4, -3, -2, -1, -0.5, -0.25, 0.25, 0.5, 1, 2, 3, 4, 6)
SPEEDS = (0.67, 0.8, 0.9, 0.95, 0.99, 1.01, 1.05, 1.1, 1.25, 1.5)
ROOM_FILES = {  # echoes recorded in real places (MIT IR Survey), never used in training
    "auditorium": "h252_Auditorium_1txts.wav",
    "gym": "h026_Gym_8txts.wav",
    "station": "h041_TrainStation_SouthStationBoston_4txts.wav",
}
COMBINED = ((0.8, -3), (0.9, 2), (1.1, -2), (1.25, 3))


def conditions() -> list[tuple[str, str, list[Step]]]:
    """(test set, condition name, edits)."""
    basic = [("time_stretch", r) for r in RATES] + [("pitch_shift", s) for s in SEMITONES]
    strength = [("time_stretch", r) for r in STRENGTH_RATES] + [("pitch_shift", s) for s in STRENGTH_SEMITONES]
    rows: list[tuple[str, str, list[Step]]] = [("indist", "original", [])]
    rows += [("indist", f"{k} {a} librosa", [Step(k, a, "librosa")]) for k, a in basic]
    for tool in (*TRAIN_TOOLS, HELD_OUT_TOOL):
        rows += [("tools", f"{k} {a} {tool}", [Step(k, a, tool)]) for k, a in basic]
    for tool in ("librosa", HELD_OUT_TOOL):
        rows += [("strength", f"{k} {a} {tool}", [Step(k, a, tool)]) for k, a in strength]
        rows += [("combined", f"stretch {r} pitch {s} {tool}",
                  [Step("time_stretch", r, tool), Step("pitch_shift", s, tool)]) for r, s in COMBINED]
    rows += [("resample", f"resample {f} {HELD_OUT_TOOL}", [Step("resample", f, HELD_OUT_TOOL)]) for f in SPEEDS]
    rows += [("mixing", name, [Step("mix", name, "pedalboard")]) for name in MIXES]
    rows += [("mixing", f"reverb {room}", [Step("reverb", room, "pedalboard")]) for room in (0.3, 0.7)]
    rows += [("rooms", room, [Step("room", room, "recorded")]) for room in ROOM_FILES]
    rows += [("rooms", "reverb 0.9", [Step("reverb", 0.9, "pedalboard")])]
    rows += [("rooms", f"{room} {k} {a} {tool}", [Step("room", room, "recorded"), Step(k, a, tool)])
             for room in ("auditorium", "station") for k, a in (("time_stretch", 1.1), ("pitch_shift", 3))
             for tool in (*TRAIN_TOOLS, HELD_OUT_TOOL)]
    rows += [("originals", "original", [])]
    rows += [("originals", f"mp3 {kbps}", [Step("mp3", kbps, "ffmpeg")]) for kbps in (128, 320)]
    return rows


def excerpt(path: Path) -> np.ndarray:
    info = sf.info(path)
    n = min(int(EXCERPT_SEC * SOURCE_SR), info.frames)
    start = random.Random(f"{SEED}:{path.stem}").randint(0, info.frames - n)
    y, _ = sf.read(path, start=start, frames=n, dtype="float32")
    return y


def in_room(y: np.ndarray, echo: np.ndarray) -> np.ndarray:
    """The song as heard in a room, as loud as before."""
    out = fftconvolve(y, echo)[:len(y)]
    return (out * y.std() / (out.std() + 1e-9)).astype(np.float32)


def make(test_set: str, steps: list[Step], y: np.ndarray) -> np.ndarray:
    if steps and steps[0].kind == "room":
        echo, _ = librosa.load(ROOMS / ROOM_FILES[str(steps[0].amount)], sr=SOURCE_SR)
        y, steps = in_room(y, echo), steps[1:]
    if test_set != "indist":
        return to_model_rate(apply_steps(y, SOURCE_SR, steps))
    # as v1 was trained and first tested: ffmpeg brings the song to 22.05 kHz, then librosa edits it
    return apply_steps(ffmpeg_to_model_rate(y), SR, steps)


def build_song(path: Path) -> list[dict[str, object]]:
    y = excerpt(path)
    rows = []
    for test_set, name, steps in conditions():
        file = Path(test_set) / name.replace(" ", "_") / f"{path.stem}.wav"
        out = TESTSETS / file
        if not out.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
            sf.write(out, make(test_set, steps, y), SR, subtype="FLOAT")
        kinds = [s.kind for s in steps if s.kind in EDITS]
        rows.append({"set": test_set, "condition": name, "song": path.stem, "edits": "|".join(kinds),
                     "steps": json.dumps([asdict(s) for s in steps]), "seed": SEED, "file": file.as_posix()})
    return rows


def main() -> None:
    songs = sorted((SOURCES / "test").glob("*.wav"))
    with ProcessPoolExecutor(JOBS) as pool:
        rows = [row for song_rows in pool.map(build_song, songs) for row in song_rows]
    RESULTS.mkdir(parents=True, exist_ok=True)
    with (RESULTS / "testsets.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} files from {len(songs)} songs")


if __name__ == "__main__":
    main()
