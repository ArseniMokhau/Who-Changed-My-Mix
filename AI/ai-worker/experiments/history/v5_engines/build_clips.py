"""Builds v5's training clips: the same songs, seeds and shares as v3, but with two more engines.

Usage:  python -m experiments.history.v5_engines.build_clips
"""

import make_pool
from dataset import list_audio, split_by_artist
from experiments.history.v5_engines.engines import TOOLS  # worker processes import this file again and get the engines
from experiments.paths import DATA, SOURCES


def main() -> None:
    split, excerpts, _ = make_pool.POOLS["train"]
    make_pool.POOLS["train"] = (split, excerpts, TOOLS)
    songs, _ = split_by_artist(list_audio(SOURCES / "train"), exclude=list_audio(SOURCES / "test"))
    out = DATA / "pools-v5"
    out.mkdir(exist_ok=True)
    make_pool.build("train", songs, out, processes=6, echoes=[])


if __name__ == "__main__":
    main()
