"""Builds the test sets and lists every file in a CSV: testsets.csv, or final.csv with `--final`.

Usage:  python -m experiments.build_testsets [--final]

The development set (50 MUSDB18 test songs) may be used often. The final set has other songs (100 from RWC) and
other rooms, and is only for the last test of a finished model.

Each test file is one 30 s excerpt with one condition applied. The excerpt position is drawn from the
seed and the song name, so every condition of a song uses the same excerpt."""

import argparse
import csv
import hashlib
import json
import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from scipy.signal import fftconvolve

from edits import (
    HEADROOM,
    HELD_OUT_TOOL,
    MIXES,
    SOURCE_SR,
    Step,
    apply_steps,
    ffmpeg_to_model_rate,
    to_model_rate,
)
from experiments.audacity import TOOL as AUDACITY
from experiments.audacity import Audacity
from experiments.paths import DATA, ECHOES, FINAL_DATA, JOBS, RESULTS, ROOMS, SOURCES, TESTSETS
from model import EDITS, SR

SEED = 2026
EXCERPT_SEC = 30.0
RATES = (0.8, 0.9, 1.1, 1.25)
SEMITONES = (-3, -1, 1, 3)
STRENGTH_RATES = (0.67, 0.75, 0.85, 0.9, 0.95, 0.97, 0.98, 0.99, 1.01, 1.02, 1.03, 1.05, 1.1, 1.15, 1.25, 1.5)
STRENGTH_SEMITONES = (-6, -4, -3, -2, -1, -0.5, -0.25, 0.25, 0.5, 1, 2, 3, 4, 6)
SPEEDS = (0.67, 0.8, 0.9, 0.95, 0.99, 1.01, 1.05, 1.1, 1.25, 1.5)
COMBINED = ((0.8, -3), (0.9, 2), (1.1, -2), (1.25, 3))
TOOLS = ("librosa", "pedalboard", "ffmpeg", HELD_OUT_TOOL)


@dataclass(frozen=True)
class Collection:
    """Songs, where their versions and the list of them go, and the echoes. Songs are also edited in the first and last room."""

    songs: Path
    files: Path
    table: Path
    exports: Path
    rooms: dict[str, Path]  # echoes recorded in real places, never used in training
    rates: tuple[float, ...]
    semitones: tuple[float, ...]


DEVELOPMENT = Collection(
    SOURCES / "test", TESTSETS, RESULTS / "testsets.csv", DATA / "audacity",
    {"auditorium": ROOMS / "h252_Auditorium_1txts.wav",  # MIT IR Survey
     "gym": ROOMS / "h026_Gym_8txts.wav",
     "station": ROOMS / "h041_TrainStation_SouthStationBoston_4txts.wav"},
    STRENGTH_RATES, STRENGTH_SEMITONES)
FINAL = Collection(
    FINAL_DATA / "songs", FINAL_DATA / "testsets", RESULTS / "final.csv", FINAL_DATA / "audacity",
    {"minster_near": ECHOES / "york" / "MRIR_YM_S1_DO_Sw_R01_Bformat.wav",  # York Minster and Ely Cathedral
     "minster_far": ECHOES / "york" / "MRIR_YM_S1_DO_Sw_R10_Bformat.wav",
     "cathedral": ECHOES / "ely" / "MRIR_EC_S0_DO_Sw_R05_Bformat.wav"},
    (0.67, 0.95, 0.97, 0.99, 1.01, 1.03, 1.05, 1.5), (-6, -0.5, -0.25, 0.25, 0.5, 6))


def conditions(collection: Collection) -> list[tuple[str, str, list[Step]]]:
    """(test set, condition name, edits)."""
    basic = [("time_stretch", r) for r in RATES] + [("pitch_shift", s) for s in SEMITONES]
    strength = [("time_stretch", r) for r in collection.rates] + [("pitch_shift", s) for s in collection.semitones]
    names = list(collection.rooms)
    rows: list[tuple[str, str, list[Step]]] = []
    if collection == DEVELOPMENT:
        rows += [("indist", "original", [])]
        rows += [("indist", f"{k} {a} librosa", [Step(k, a, "librosa")]) for k, a in basic]
    for tool in TOOLS:
        rows += [("tools", f"{k} {a} {tool}", [Step(k, a, tool)]) for k, a in basic]
    for tool in ("librosa", HELD_OUT_TOOL):
        rows += [("strength", f"{k} {a} {tool}", [Step(k, a, tool)]) for k, a in strength]
        rows += [("combined", f"stretch {r} pitch {s} {tool}",
                  [Step("time_stretch", r, tool), Step("pitch_shift", s, tool)]) for r, s in COMBINED]
    rows += [("resample", f"resample {f} {HELD_OUT_TOOL}", [Step("resample", f, HELD_OUT_TOOL)]) for f in SPEEDS]
    rows += [("mixing", name, [Step("mix", name, "pedalboard")]) for name in MIXES]
    rows += [("mixing", f"reverb {room}", [Step("reverb", room, "pedalboard")]) for room in (0.3, 0.7)]
    rows += [("rooms", room, [Step("room", room, "recorded")]) for room in names]
    rows += [("rooms", "reverb 0.9", [Step("reverb", 0.9, "pedalboard")])]
    rows += [("rooms", f"{room} {k} {a} {tool}", [Step("room", room, "recorded"), Step(k, a, tool)])
             for room in (names[0], names[-1]) for k, a in (("time_stretch", 1.1), ("pitch_shift", 3))
             for tool in TOOLS]
    rows += [("originals", "original", [])]
    rows += [("originals", f"mp3 {kbps}", [Step("mp3", kbps, "ffmpeg")]) for kbps in (128, 320)]
    rows += [("audacity", f"{k} {a} {AUDACITY}", [Step(k, a, AUDACITY)])
             for k, a in (*basic, *(("resample", r) for r in RATES))]
    rows += [("audacity", "export", [Step("export", "wav16", AUDACITY)])]
    return rows


def excerpt(path: Path) -> np.ndarray:
    info = sf.info(path)
    n = min(int(EXCERPT_SEC * SOURCE_SR), info.frames)
    start = random.Random(f"{SEED}:{path.stem}").randint(0, info.frames - n)
    y, _ = sf.read(path, start=start, frames=n, dtype="float32")
    return y


def load_echo(path: Path) -> np.ndarray:
    """The first channel, which hears all directions alike in recordings with several."""
    echo, sr = sf.read(path, dtype="float32", always_2d=True)
    return librosa.resample(echo[:, 0], orig_sr=sr, target_sr=SOURCE_SR)


def in_room(y: np.ndarray, echo: np.ndarray) -> np.ndarray:
    """The song as heard in a room, as loud as before."""
    out = fftconvolve(y, echo)[:len(y)]
    return (out * y.std() / (out.std() + 1e-9)).astype(np.float32)


def make(collection: Collection, test_set: str, steps: list[Step], y: np.ndarray) -> np.ndarray:
    if steps and steps[0].kind == "room":
        y, steps = in_room(y, load_echo(collection.rooms[str(steps[0].amount)])), steps[1:]
    if test_set != "indist":
        return to_model_rate(apply_steps(y, SOURCE_SR, steps))
    # as v1 was trained and first tested: ffmpeg brings the song to 22.05 kHz, then librosa edits it
    return apply_steps(ffmpeg_to_model_rate(y), SR, steps)


def file_name(name: str) -> str:
    return name.replace(" ", "_")


def export_from_audacity(collection: Collection, songs: list[Path]) -> None:
    """Audacity is one program with one window, so its edits are made first, one after another."""
    jobs = [(song, name, steps) for song in songs for test_set, name, steps in conditions(collection)
            if test_set == "audacity" and not (collection.exports / file_name(name) / f"{song.stem}.wav").exists()]
    if not jobs:
        return
    with Audacity() as program:
        for song, name, steps in jobs:
            source = collection.exports / "excerpts" / f"{song.stem}.wav"
            if not source.exists():
                source.parent.mkdir(parents=True, exist_ok=True)
                sf.write(source, excerpt(song) * HEADROOM, SOURCE_SR, subtype="FLOAT")
            out = collection.exports / file_name(name) / f"{song.stem}.wav"
            out.parent.mkdir(exist_ok=True)
            program.edit(source, [s for s in steps if s.kind != "export"], out)


def build_song(collection: Collection, path: Path) -> list[dict[str, object]]:
    y = excerpt(path)
    rows = []
    for test_set, name, steps in conditions(collection):
        file = Path(test_set) / file_name(name) / f"{path.stem}.wav"
        out = collection.files / file
        if not out.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
            if test_set == "audacity":
                made = to_model_rate(sf.read(collection.exports / file_name(name) / out.name, dtype="float32")[0] / HEADROOM)
            else:
                made = make(collection, test_set, steps, y)
            sf.write(out, made, SR, subtype="FLOAT")
        kinds = [s.kind for s in steps if s.kind in EDITS]
        rows.append({"set": test_set, "condition": name, "song": path.stem, "edits": "|".join(kinds),
                     "steps": json.dumps([asdict(s) for s in steps]), "seed": SEED, "file": file.as_posix()}
                    | ({"sha256": hashlib.sha256(out.read_bytes()).hexdigest()} if collection == FINAL else {}))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--final", action="store_true")
    collection = FINAL if ap.parse_args().final else DEVELOPMENT
    songs = sorted(collection.songs.glob("*.wav"))
    export_from_audacity(collection, songs)
    with ProcessPoolExecutor(JOBS) as pool:
        built = pool.map(build_song, [collection] * len(songs), songs)
        rows = [row for song_rows in built for row in song_rows]
    RESULTS.mkdir(parents=True, exist_ok=True)
    with collection.table.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} files from {len(songs)} songs")


if __name__ == "__main__":
    main()
