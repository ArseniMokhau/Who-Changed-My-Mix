"""Runs one method on every test file and saves one row per file.

Usage:  python -m experiments.evaluate v1 weights/v1/mixauditor.pt [--final]

`--final` uses the final test set. Each model gets one answer from it, after every choice has been made.
"""

import argparse
import csv
import hashlib
import io
from collections.abc import Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

from analysis_result import detected_edits, file_probabilities
from detector import THRESHOLD, Detector
from experiments.build_testsets import DEVELOPMENT, FINAL, Collection
from experiments.paths import FINAL_PREDICTIONS, PREDICTIONS


def read_testsets(collection: Collection = DEVELOPMENT) -> list[dict[str, str]]:
    with collection.table.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def prediction_file(name: str, final: bool = False) -> Path:
    file = (FINAL_PREDICTIONS if final else PREDICTIONS) / f"{name}.csv"
    if final and file.exists():
        raise SystemExit(f"{name} has already been tested on the final set. A second look would make it a development set.")
    return file


def write_predictions(name: str, classes: list[str], probs: Iterable[np.ndarray], multi_label: bool,
                      final: bool = False) -> None:
    """`probs` has one array per test file: a row per segment, `original` first."""
    file, out = prediction_file(name, final), []
    for row, p in zip(read_testsets(FINAL if final else DEVELOPMENT), probs, strict=True):
        mean = file_probabilities(p.tolist(), multi_label)
        found = detected_edits(mean, classes, THRESHOLD, multi_label)
        out.append({"set": row["set"], "condition": row["condition"], "song": row["song"], "edits": row["edits"],
                    "score": round(1 - mean[0], 5), "found": "|".join(found),
                    "segments": len(p), "segments_flagged": int((1 - p[:, 0] > THRESHOLD).sum())}
                   | {f"p_{c}": round(float(v), 5) for c, v in zip(classes, mean, strict=True)})
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, out[0].keys())
        writer.writeheader()
        writer.writerows(out)
    print(f"{name}: {len(out)} files")


def read_audio(folder: Path, row: dict[str, str]) -> np.ndarray:
    data = (folder / row["file"]).read_bytes()
    if "sha256" in row and hashlib.sha256(data).hexdigest() != row["sha256"]:
        raise ValueError(f"{row['file']} has changed since the final set was built.")
    return sf.read(io.BytesIO(data), dtype="float32")[0]


def test_audio(collection: Collection = DEVELOPMENT) -> Iterator[np.ndarray]:
    with ThreadPoolExecutor(6) as pool:
        yield from pool.map(lambda r: read_audio(collection.files, r), read_testsets(collection), buffersize=64)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("weights", type=Path)
    ap.add_argument("--final", action="store_true")
    a = ap.parse_args()
    prediction_file(a.name, a.final)  # refuse before the work, not after it
    detector = Detector(a.weights, "cuda" if torch.cuda.is_available() else "cpu")
    audio = test_audio(FINAL if a.final else DEVELOPMENT)
    write_predictions(a.name, detector.classes, (detector.segment_probs(y)[1] for y in audio), detector.multi_label, a.final)


if __name__ == "__main__":
    main()
