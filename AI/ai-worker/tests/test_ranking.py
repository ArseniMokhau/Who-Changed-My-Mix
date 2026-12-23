"""The rank score and the false alarm count per song, on made-up scores."""

import numpy as np
import pytest

from experiments.development import accused_songs
from experiments.ranking import differences, rank_scores, ranked_above


def made_up(shift: float, seed: int = 0) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray]]:
    edited = {"val": np.arange(400) % 2 == 0, "rooms": np.arange(400) % 2 == 0, "unseen": np.ones(40, bool), "whole": np.ones(40, bool)}
    rng = np.random.default_rng(seed)
    return {n: np.clip(rng.uniform(0, 0.4, (len(e), 3)) + shift * e[:, None], 0, 1) for n, e in edited.items()}, edited


def test_ranked_above_is_one_when_separated_and_half_when_equal() -> None:
    assert ranked_above(np.array([0.8, 0.9]), np.array([0.1, 0.2])) == 1.0
    assert ranked_above(np.array([0.5, 0.5]), np.array([0.5])) == 0.5


def test_a_weight_counts_like_a_repeated_excerpt() -> None:
    edited, unedited = np.array([0.3, 0.7]), np.array([0.1, 0.5])

    weighted = ranked_above(edited, unedited, np.array([1.0, 2.0]), np.array([1.0, 3.0]))

    assert weighted == pytest.approx(ranked_above(edited.repeat([1, 2]), unedited.repeat([1, 3])))


def test_a_less_careful_model_does_not_rank_higher() -> None:
    scores, edited = made_up(0.2)
    louder = {n: s ** 0.5 for n, s in scores.items()}  # the same order, every score higher

    assert rank_scores(louder, edited) == pytest.approx(rank_scores(scores, edited))


def test_a_clearly_worse_version_stays_worse_on_other_songs() -> None:
    good, edited = made_up(0.3)
    bad, _ = made_up(0.05, seed=1)
    songs = {n: np.array([f"song {i % 7}" for i in range(len(e))]) for n, e in edited.items()}

    rows = differences({"v3": [good], "worse": [bad]}, edited, songs)

    assert {r["version"] for r in rows} == {"worse"}
    assert all(float(str(r["high95"])) < 0 for r in rows)


def test_false_alarms_are_counted_by_song() -> None:
    row = {"set": "mixing", "condition": "eq_bass", "edits": "", "song": "a", "found": "resample"}

    assert accused_songs([row, row | {"condition": "compression"}, row | {"song": "b", "found": ""}]) == {"a"}
