"""The ranking at one shared false alarm rate, on made-up scores."""

import numpy as np
import pytest

from experiments.ranking import ranked_above, ranking_row, threshold_for


def test_the_threshold_flags_at_most_the_allowed_share() -> None:
    unedited = np.arange(200) / 200

    assert (unedited > threshold_for(unedited, 0.01)).sum() == 2
    assert (np.zeros(50) > threshold_for(np.zeros(50), 0.05)).sum() == 0


def test_ranked_above_is_one_when_separated_and_half_when_equal() -> None:
    assert ranked_above(np.array([0.8, 0.9]), np.array([0.1, 0.2])) == 1.0
    assert ranked_above(np.array([0.5, 0.5]), np.array([0.5])) == 0.5


def test_a_less_careful_model_does_not_rank_higher() -> None:
    edited = {"val": np.arange(400) % 2 == 0, "rooms": np.arange(400) % 2 == 0,
              "unseen": np.ones(10, bool), "whole": np.ones(10, bool)}
    rng = np.random.default_rng(0)
    scores = {n: np.clip(rng.uniform(0, 0.4, (len(e), 3)) + 0.2 * e[:, None], 0, 1) for n, e in edited.items()}
    louder = {n: s ** 0.5 for n, s in scores.items()}  # the same order, every score higher

    assert ranking_row("a", louder, edited) == pytest.approx(ranking_row("a", scores, edited))
