"""Runs one method on every test file and saves one row per file.

Usage:  python -m experiments.evaluate v1 weights/v1/mixauditor.pt
"""

import argparse
import csv
from collections.abc import Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

from analysis_result import detected_edits, file_probabilities
from detector import THRESHOLD, Detector
from experiments.paths import PREDICTIONS, RESULTS, TESTSETS


def read_testsets() -> list[dict[str, str]]:
    with (RESULTS / "testsets.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_predictions(name: str, classes: list[str], probs: Iterable[np.ndarray], multi_label: bool) -> None:
    """`probs` has one array per test file: a row per segment, `original` first."""
    out = []
    for row, p in zip(read_testsets(), probs, strict=True):
        mean = file_probabilities(p.tolist(), multi_label)
        found = detected_edits(mean, classes, THRESHOLD, multi_label)
        out.append({"set": row["set"], "condition": row["condition"], "song": row["song"], "edits": row["edits"],
                    "score": round(1 - mean[0], 5), "found": "|".join(found),
                    "segments": len(p), "segments_flagged": int((1 - p[:, 0] > THRESHOLD).sum())}
                   | {f"p_{c}": round(float(v), 5) for c, v in zip(classes, mean, strict=True)})
    PREDICTIONS.mkdir(parents=True, exist_ok=True)
    with (PREDICTIONS / f"{name}.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, out[0].keys())
        writer.writeheader()
        writer.writerows(out)
    print(f"{name}: {len(out)} files")


def test_audio() -> Iterator[np.ndarray]:
    with ThreadPoolExecutor(6) as pool:
        yield from pool.map(lambda r: sf.read(TESTSETS / r["file"], dtype="float32")[0], read_testsets(), buffersize=64)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("weights", type=Path)
    a = ap.parse_args()
    detector = Detector(a.weights, "cuda" if torch.cuda.is_available() else "cpu")
    write_predictions(a.name, detector.classes, (detector.segment_probs(y)[1] for y in test_audio()), detector.multi_label)


if __name__ == "__main__":
    main()
