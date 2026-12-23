"""v7's own idea: half of the pitch shifts in training are whole semitones, which keep the music in tune.

Usage:  python -m experiments.history.v7_whole_semitones.build_clips

The check on whole semitones showed why: all versions up to v3c named 3 to 8 % of them correctly, against 21 to 40 %
of the other pitch shifts. They had learned "out of tune means pitch shift". Everything else is as in v5."""

import random

import dataset
import make_pool
from dataset import MAX_STEPS, draw_semitones, list_audio, split_by_artist
from experiments.history.v5_engines.engines import TOOLS
from experiments.paths import DATA, SOURCES

WHOLE_SHARE = 0.5


def draw(rng: random.Random) -> float:
    if rng.random() < WHOLE_SHARE:
        return float(rng.choice([-1, 1]) * rng.randint(1, int(MAX_STEPS)))
    return draw_semitones(rng)


dataset.draw_semitones = draw  # worker processes import this file again, so they draw the same way


def main() -> None:
    split, excerpts, _ = make_pool.POOLS["train"]
    make_pool.POOLS["train"] = (split, excerpts, TOOLS)
    songs, _ = split_by_artist(list_audio(SOURCES / "train"), exclude=list_audio(SOURCES / "test"))
    out = DATA / "pools-v7"
    out.mkdir(exist_ok=True)
    make_pool.build("train", songs, out, processes=3, echoes=[])


if __name__ == "__main__":
    main()
