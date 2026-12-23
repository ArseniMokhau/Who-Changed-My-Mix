"""Splits, random edits and thresholds. No real audio."""

import random

import numpy as np
import torch

from dataset import MAX_RATIO, MAX_STEPS, artist, draw_edits, split_by_artist, targets
from detector import calibrate
from edits import HELD_OUT_TOOL, TRAIN_TOOLS
from train import choose_thresholds, hide_parts

SONGS = [f"Artist {i // 2} - Song {i}.wav" for i in range(40)]


def test_split_shares_no_artist_and_drops_test_artists() -> None:
    train, val = split_by_artist(SONGS, exclude=["Artist 3 - Another.wav"])

    train_artists, val_artists = {artist(f) for f in train}, {artist(f) for f in val}
    assert val and not train_artists & val_artists
    assert "artist 3" not in train_artists | val_artists
    assert len(train) + len(val) == len(SONGS) - 2


def test_drawn_edits_stay_in_range_and_never_use_the_held_out_tool() -> None:
    rng = random.Random(1)
    steps = [s for _ in range(2000) for s in draw_edits(rng)]

    assert {s.tool for s in steps} == set(TRAIN_TOOLS) - {HELD_OUT_TOOL}
    ratios = [s.amount for s in steps if s.kind in ("time_stretch", "resample")]
    assert min(ratios) >= 1 / MAX_RATIO - 1e-9 and max(ratios) <= MAX_RATIO + 1e-9
    assert max(abs(s.amount) for s in steps if s.kind == "pitch_shift") <= MAX_STEPS


def test_combined_edits_have_two_yes_answers() -> None:
    assert targets(["time_stretch", "pitch_shift"]) == [1, 1, 0]
    assert targets(["mp3"]) == [0, 0, 0]


def test_reverb_comes_before_or_after_an_edit_and_is_never_an_answer() -> None:
    rng = random.Random(1)
    clips = [[s.kind for s in draw_edits(rng)] for _ in range(4000)]

    for edited in (True, False):
        group = [k for k in clips if (len(set(k) - {"reverb"}) > 0) == edited]
        assert 0.26 < sum("reverb" in k for k in group) / len(group) < 0.34
    assert ["reverb", "time_stretch"] in clips and ["time_stretch", "reverb"] in clips
    assert targets(["reverb"]) == [0, 0, 0]


def test_thresholds_flag_at_most_one_percent_of_unedited_segments() -> None:
    probs = np.random.default_rng(0).random((2000, 4)) * 0.6

    thresholds = choose_thresholds(probs, 0.01)

    flagged = (probs > thresholds).any(axis=1).mean()
    assert 0.005 < flagged <= 0.01


def test_calibration_puts_each_threshold_on_one_half() -> None:
    thresholds = np.array([0.2, 0.9])
    logits = np.log(thresholds / (1 - thresholds))

    assert np.allclose(calibrate(logits[None], thresholds), 0.5)
    assert calibrate(logits[None] + 0.1, thresholds).min() > 0.5


def test_hidden_parts_are_blank_and_most_of_the_picture_stays() -> None:
    x = hide_parts(torch.ones(2, 2, 60, 80), torch.Generator().manual_seed(3))

    assert 0 < (x == 0).float().mean() < 0.6
    assert torch.equal(x[0], x[1])
