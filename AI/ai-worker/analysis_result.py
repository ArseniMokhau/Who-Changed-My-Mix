"""Turns per-segment class probabilities into the analysis result the API stores."""

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def summarise_segments(
    segment_probs: Sequence[Sequence[float]],
    start_samples: Sequence[int],
    sample_rate: int,
    segment_len: int,
    classes: Sequence[str],
    threshold: float,
) -> dict[str, Any]:
    """`classes[0]` must be the unmodified class. The score is 1 minus its mean probability."""
    mean = [sum(column) / len(segment_probs) for column in zip(*segment_probs, strict=True)]
    score = 1.0 - mean[0]
    is_manipulated = score > threshold
    if is_manipulated:
        edits = mean[1:]
        label = classes[1 + edits.index(max(edits))]
    else:
        label = classes[0]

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
        "manipulation_score": round(score, 4),
        "is_manipulated": is_manipulated,
        "label": label,
        "class_probabilities": {name: round(p, 4) for name, p in zip(classes, mean, strict=True)},
        "segments": segments,
    }


def model_version(weights: Path) -> str:
    """Identifies the trained model by its weights file and when that file was written."""
    written = datetime.fromtimestamp(weights.stat().st_mtime, tz=UTC)
    return f"{weights.name}@{written.isoformat(timespec='seconds')}"
