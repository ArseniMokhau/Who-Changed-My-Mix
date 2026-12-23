from datetime import UTC, datetime
from pathlib import Path

import pytest

from analysis_result import model_version, summarise_segments

CLASSES = ("original", "time_stretch", "pitch_shift")
SR = 100  # small sample rate keeps the numbers readable
SEGMENT_LEN = 300  # 3 s at 100 Hz


def summarise(probs: list[list[float]], starts: list[int]) -> dict:
    return summarise_segments(probs, starts, SR, SEGMENT_LEN, CLASSES, threshold=0.5)


def test_one_entry_per_segment_with_times_and_probabilities() -> None:
    result = summarise([[0.9, 0.05, 0.05], [0.2, 0.7, 0.1]], [0, 450])

    assert result["segments"] == [
        {"index": 0, "startSec": 0.0, "endSec": 3.0,
         "probs": {"original": 0.9, "time_stretch": 0.05, "pitch_shift": 0.05}},
        {"index": 1, "startSec": 4.5, "endSec": 7.5,
         "probs": {"original": 0.2, "time_stretch": 0.7, "pitch_shift": 0.1}},
    ]


def test_score_is_one_minus_mean_original_probability() -> None:
    result = summarise([[0.2, 0.7, 0.1], [0.4, 0.5, 0.1]], [0, 300])

    assert result["manipulation_score"] == pytest.approx(0.7)
    assert result["is_manipulated"] is True


def test_label_is_the_most_likely_manipulation_when_manipulated() -> None:
    # Mean: original 0.3, time_stretch 0.25, pitch_shift 0.45.
    result = summarise([[0.3, 0.4, 0.3], [0.3, 0.1, 0.6]], [0, 300])

    assert result["label"] == "pitch_shift"


def test_label_is_original_when_not_manipulated() -> None:
    # Score 0.4 is below the threshold, even though time_stretch beats pitch_shift.
    result = summarise([[0.6, 0.3, 0.1]], [0])

    assert result["is_manipulated"] is False
    assert result["label"] == "original"


def test_a_multi_label_file_can_have_two_edits() -> None:
    # The model says yes to both edits; `original` is as unlikely as the strongest edit is likely.
    result = summarise_segments([[0.1, 0.7, 0.9], [0.2, 0.6, 0.8]], [0, 300], SR, SEGMENT_LEN, CLASSES, 0.5, True)

    assert result["edits"] == ["pitch_shift", "time_stretch"]
    assert result["label"] == "pitch_shift"
    assert result["manipulation_score"] == pytest.approx(0.85)


def test_model_version_is_file_name_and_modification_time(tmp_path: Path) -> None:
    weights = tmp_path / "mixauditor.pt"
    weights.write_bytes(b"weights")
    stamp = datetime(2026, 10, 26, 21, 13, 5, tzinfo=UTC).timestamp()
    import os

    os.utime(weights, (stamp, stamp))

    assert model_version(weights) == "mixauditor.pt@2026-10-26T21:13:05+00:00"
