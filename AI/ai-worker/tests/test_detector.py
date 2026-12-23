"""All three kinds of checkpoint, with small untrained networks and noise instead of songs."""

from pathlib import Path

import numpy as np
import pytest
import torch

from detector import MAX_SEGMENTS, Detector, segment_starts
from model import CLASSES, EDITS, SEGMENT_LEN, MixAuditorModel, MixAuditorModelV2, MixAuditorModelV3

NOISE = np.random.default_rng(0).standard_normal(4 * SEGMENT_LEN).astype(np.float32) * 0.1


@pytest.fixture
def v1(tmp_path: Path) -> Detector:
    torch.save({"state_dict": MixAuditorModel().state_dict(), "classes": CLASSES}, tmp_path / "v1.pt")
    return Detector(tmp_path / "v1.pt")


@pytest.fixture
def v2(tmp_path: Path) -> Detector:
    torch.save({"state_dict": MixAuditorModelV2().state_dict(), "classes": ["original", *EDITS],
                "multi_label": True, "thresholds": [0.5] * len(EDITS), "n_mels": 0}, tmp_path / "v2.pt")
    return Detector(tmp_path / "v2.pt")


@pytest.fixture
def v3(tmp_path: Path) -> Detector:
    torch.save({"state_dict": MixAuditorModelV3().state_dict(), "classes": ["original", *EDITS], "multi_label": True,
                "pitch_view": True, "thresholds": [0.5] * len(EDITS), "n_mels": 0}, tmp_path / "v3.pt")
    return Detector(tmp_path / "v3.pt")


def test_v1_gives_one_class_per_segment(v1: Detector) -> None:
    _, probs = v1.segment_probs(NOISE)

    assert probs.shape == (4, 3)
    assert np.allclose(probs.sum(axis=1), 1)


def test_v2_gives_one_answer_per_edit(v2: Detector) -> None:
    _, probs = v2.segment_probs(NOISE)

    assert probs.shape == (4, 1 + len(EDITS))
    assert np.allclose(probs[:, 0], 1 - probs[:, 1:].max(axis=1))


def test_v3_looks_at_the_pitch_picture_too(v3: Detector) -> None:
    _, probs = v3.segment_probs(NOISE)
    with torch.no_grad():
        v3.model.head[1].weight[:, 128:] += 1  # the part of the last layer that listens to the pitch network
    _, changed = v3.segment_probs(NOISE)

    assert probs.shape == (4, 1 + len(EDITS))
    assert not np.allclose(probs, changed)


def test_a_segment_scores_the_same_alone_and_in_a_batch(v1: Detector) -> None:
    loud = np.concatenate([NOISE, 50 * NOISE])

    alone, together = v1.segment_probs(NOISE)[1], v1.segment_probs(loud)[1]

    assert np.allclose(alone, together[:4], atol=1e-4)


def test_short_audio_is_padded_and_long_audio_is_sampled(v1: Detector) -> None:
    assert len(v1.segment_probs(NOISE[:1000])[1]) == 1
    assert len(segment_starts(100 * SEGMENT_LEN, SEGMENT_LEN)) == MAX_SEGMENTS
