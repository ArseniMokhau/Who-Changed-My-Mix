"""Measures the analysis time per file on the CPU, for the detector and for the two-file comparison.

Usage:  python -m experiments.speed weights/v3/mixauditor-v3.pt

Whole test songs, read from disk like an upload. The first file warms everything up and is not counted."""

import csv
import platform
import sys
import time
from pathlib import Path

import librosa
import numpy as np
import torch

from compare import compare, load
from detector import Detector
from experiments.paths import RESULTS, SOURCES
from model import SR

SONGS = 10


def main() -> None:
    detector = Detector(Path(sys.argv[1]))
    songs = sorted((SOURCES / "test").glob("*.wav"))[:: 50 // SONGS][:SONGS]
    rows = []
    for song in [songs[0], *songs]:
        t0 = time.perf_counter()
        y, _ = librosa.load(song, sr=SR, mono=True)
        t1 = time.perf_counter()
        detector.segment_probs(y)
        t2 = time.perf_counter()
        original = load(str(song))
        compare(original, original[SR:])
        rows.append({"song": song.stem, "length_s": round(len(y) / SR, 1), "load_s": round(t1 - t0, 3),
                     "model_s": round(t2 - t1, 3), "analyse_s": round(t2 - t0, 3),
                     "compare_s": round(time.perf_counter() - t2, 3)})
    rows = rows[1:]
    with (RESULTS / "speed.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(platform.processor(), torch.get_num_threads(), "threads")
    for key in ("length_s", "load_s", "model_s", "analyse_s", "compare_s"):
        values = [float(str(r[key])) for r in rows]
        print(f"{key:10s} median {np.median(values):7.2f}  max {max(values):7.2f}")


if __name__ == "__main__":
    main()
