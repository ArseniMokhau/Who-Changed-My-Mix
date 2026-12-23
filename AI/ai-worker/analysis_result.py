"""Turns per-segment class probabilities into the analysis result the API stores."""

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def file_probabilities(segment_probs: Sequence[Sequence[float]], multi_label: bool) -> list[float]:
    """Mean probability of each class over the segments, `original` first.

    With one yes/no answer per edit, a file is original only as far as its most likely edit is unlikely."""
    mean = [sum(column) / len(segment_probs) for column in zip(*segment_probs, strict=True)]
    return [1.0 - max(mean[1:]), *mean[1:]] if multi_label else mean


def detected_edits(probs: Sequence[float], classes: Sequence[str], threshold: float, multi_label: bool) -> list[str]:
    """Edits found in a file, most likely first. `classes[0]` must be the unmodified class."""
    if 1.0 - probs[0] <= threshold:
        return []
    ranked = sorted(zip(probs[1:], classes[1:], strict=True), key=lambda pair: -pair[0])
    return [name for p, name in ranked if p > threshold] if multi_label else [ranked[0][1]]


def summarise_segments(
    segment_probs: Sequence[Sequence[float]],
    start_samples: Sequence[int],
    sample_rate: int,
    segment_len: int,
    classes: Sequence[str],
    threshold: float,
    multi_label: bool = False,
) -> dict[str, Any]:
    """The score is 1 minus the probability of `original`, and the label the most likely edit above the threshold."""
    mean = file_probabilities(segment_probs, multi_label)
    edits = detected_edits(mean, classes, threshold, multi_label)
    segments = [
        {
            "index": index,
            "startSec": round(start / sample_rate, 2),
            "endSec": round((start + segment_len) / sample_rate, 2),
            "probs": {name: round(float(p), 4) for name, p in zip(classes, probs, strict=True)},
        }
        for index, (start, probs) in enumerate(zip(start_samples, segment_probs, strict=True))
    ]
    return {
        "manipulation_score": round(1.0 - mean[0], 4),
        "is_manipulated": bool(edits),
        "label": edits[0] if edits else classes[0],
        "edits": edits,
        "class_probabilities": {name: round(p, 4) for name, p in zip(classes, mean, strict=True)},
        "segments": segments,
    }


def model_version(weights: Path) -> str:
    """Identifies the trained model by its weights file and when that file was written."""
    written = datetime.fromtimestamp(weights.stat().st_mtime, tz=UTC)
    return f"{weights.name}@{written.isoformat(timespec='seconds')}"
