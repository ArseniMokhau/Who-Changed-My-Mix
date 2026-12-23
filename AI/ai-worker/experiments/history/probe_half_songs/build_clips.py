"""A question, not a candidate: would more songs help? This keeps v3's clips from every second training song.

Usage:  python -m experiments.history.probe_half_songs.build_clips
"""

import csv

import numpy as np

from experiments.paths import DATA


def main() -> None:
    source, out = DATA / "pools-v3", DATA / "pools-half"
    out.mkdir(exist_ok=True)
    with (source / "train.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    songs = set(sorted({r["song"] for r in rows})[::2])
    keep = [i for i, r in enumerate(rows) if r["song"] in songs]
    clips = np.load(source / "train.npy", mmap_mode="r")
    kept = np.lib.format.open_memmap(out / "train.npy", "w+", np.int16, (len(keep), clips.shape[1]))
    for start in range(0, len(keep), 1000):
        kept[start:start + 1000] = clips[keep[start:start + 1000]]
    with (out / "train.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows[i] for i in keep)
    print(f"{len(keep)} clips from {len(songs)} songs")


if __name__ == "__main__":
    main()
