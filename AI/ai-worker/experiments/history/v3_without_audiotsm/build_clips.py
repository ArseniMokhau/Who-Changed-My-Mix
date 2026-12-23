"""Builds v3's training clips with v2's three tools: the same songs, excerpts, echoes and resamplers, but no audiotsm.

Usage:  python -m experiments.history.v3_without_audiotsm.build_clips
"""

import make_pool
from dataset import list_audio, split_by_artist
from edits import TRAIN_TOOLS, WSOLA
from experiments.history.v3_without_audiotsm.version import TRAIN_CLIPS
from experiments.paths import DATA, SOURCES

TOOLS = tuple(tool for tool in TRAIN_TOOLS if tool not in WSOLA)


def main() -> None:
    split, excerpts, _ = make_pool.POOLS["train"]
    make_pool.POOLS["train"] = (split, excerpts, TOOLS)
    songs, _ = split_by_artist(list_audio(SOURCES / "train"), exclude=list_audio(SOURCES / "test"))
    out = DATA / TRAIN_CLIPS
    out.mkdir(exist_ok=True)
    make_pool.build("train", songs, out, processes=4, echoes=[])


if __name__ == "__main__":
    main()
