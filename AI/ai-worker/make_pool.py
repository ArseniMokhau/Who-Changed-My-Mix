"""Prepares the edited training clips once, so that every training run and every method sees the same data.

Usage:  python make_pool.py path/to/sources path/to/pools [--only train|train_librosa|val|calibration|rooms --echoes path]

`rooms` holds validation songs in a real place (recorded echoes), which training never hears.
"""

import argparse
import csv
import json
import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pedalboard
import soundfile as sf

from dataset import add_noise_steps, draw_edits, list_audio, split_by_artist
from edits import SOURCE_SR, TRAIN_TOOLS, Step, apply_steps, in_room, load_echo, to_model_rate
from model import SR

CLIP_LEN = 4 * SR  # longer than a 3 s segment, so training can crop at random
CLIPS_PER_JOB = 3
JOB_SEC = 12.0
MARGIN_SEC = 1.0  # the edges of an edited excerpt are not used
SEED = 7
# name: (split, excerpts, tools)
POOLS = {
    "train": ("train", 10000, TRAIN_TOOLS),
    "train_librosa": ("train", 10000, ("librosa",)),
    "val": ("val", 1400, TRAIN_TOOLS),
    "calibration": ("val", 900, ()),
    "rooms": ("val", 600, TRAIN_TOOLS),
}


def random_finish(rng: random.Random) -> list[pedalboard.Plugin]:
    """Mixing moves and MP3 that say nothing about the answer, so the model learns to ignore them."""
    board: list[pedalboard.Plugin] = []
    if rng.random() < 0.3:
        board += [pedalboard.LowShelfFilter(rng.uniform(80, 300), gain_db=rng.uniform(-6, 6)),
                  pedalboard.PeakFilter(rng.uniform(400, 5000), gain_db=rng.uniform(-6, 6), q=rng.uniform(0.5, 2)),
                  pedalboard.HighShelfFilter(rng.uniform(4000, 9000), gain_db=rng.uniform(-8, 6))]
    if rng.random() < 0.2:
        board.append(pedalboard.Compressor(threshold_db=rng.uniform(-30, -12), ratio=rng.uniform(2, 6)))
    if rng.random() < 0.2:
        board.append(pedalboard.MP3Compressor(vbr_quality=rng.uniform(0, 6)))
    return board


def make_clips(job: tuple[str, int, tuple[str, ...], Path | None]) -> tuple[np.ndarray, list[Step]] | None:
    path, seed, tools, echo = job
    rng = random.Random(seed)
    if tools:
        steps = draw_edits(rng, tools)
    else:  # calibration: unedited songs only, every third one as MP3
        steps = add_noise_steps(rng, [Step("mp3", rng.choice([128, 320]), "ffmpeg")] if rng.random() < 1 / 3 else [])
    faster = np.prod([float(s.amount) for s in steps if s.kind in ("time_stretch", "resample")])
    frames = int((JOB_SEC + 2 * MARGIN_SEC) * max(float(faster), 0.7) * SOURCE_SR)
    info = sf.info(path)
    if info.frames <= frames:
        return None
    y, _ = sf.read(path, start=rng.randint(0, info.frames - frames), frames=frames, dtype="float32")
    if echo:
        y = in_room(y, load_echo(echo))
    y = apply_steps(y, SOURCE_SR, steps)
    if tools and (board := random_finish(rng)):
        y = pedalboard.Pedalboard(board)(y, SOURCE_SR)
    y = to_model_rate(y)
    start = (len(y) - CLIPS_PER_JOB * CLIP_LEN) // 2
    clips = y[start:start + CLIPS_PER_JOB * CLIP_LEN].reshape(CLIPS_PER_JOB, CLIP_LEN)
    return (np.clip(clips, -1, 1) * 32767).astype(np.int16), steps


def build(name: str, songs: list[str], out: Path, processes: int, echoes: list[Path]) -> None:
    _, excerpts, tools = POOLS[name]
    jobs = [(songs[i % len(songs)], SEED * 1_000_000 + i, tools, echoes[i % len(echoes)] if name == "rooms" else None)
            for i in range(excerpts)]
    clips = np.lib.format.open_memmap(out / f"{name}.tmp.npy", "w+", np.int16, (excerpts * CLIPS_PER_JOB, CLIP_LEN))
    rows: list[dict[str, str]] = []
    with ProcessPoolExecutor(processes) as pool:
        for (path, seed, *_), made in zip(jobs, pool.map(make_clips, jobs, chunksize=8), strict=True):
            if made is None:
                continue
            n = len(rows)
            clips[n:n + CLIPS_PER_JOB] = made[0]
            rows += [{"song": Path(path).stem, "seed": str(seed), "steps": json.dumps([asdict(s) for s in made[1]])}
                     ] * CLIPS_PER_JOB
    np.save(out / f"{name}.npy", clips[:len(rows)])
    del clips
    (out / f"{name}.tmp.npy").unlink()
    with (out / f"{name}.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, ["song", "seed", "steps"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"{name}: {len(rows)} clips from {len(songs)} songs", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("sources", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--only", choices=list(POOLS))
    ap.add_argument("--echoes", type=Path, help="folder of recorded echoes, for the pool `rooms`")
    ap.add_argument("--processes", type=int, default=10)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    train, val = split_by_artist(list_audio(a.sources / "train"), exclude=list_audio(a.sources / "test"))
    echoes = sorted(a.echoes.glob("*.wav")) if a.echoes else []
    for name in [a.only] if a.only else [n for n in POOLS if n != "rooms" or echoes]:
        build(name, train if POOLS[name][0] == "train" else val, a.out, a.processes, echoes)


if __name__ == "__main__":
    main()
