"""Finding a stem in a mix, on generated sound (synthetic data, tests only)."""

import numpy as np
import pedalboard
import pytest

from compare import SR
from find_stem import find_stem


def noise(seed: int) -> np.ndarray:
    return (0.1 * np.random.default_rng(seed).standard_normal(10 * SR)).astype(np.float32)


def test_finds_a_stem_that_is_in_the_mix_and_where() -> None:
    stem = noise(1)
    mix = noise(2) + np.concatenate([np.zeros(SR // 2, dtype=np.float32), 0.3 * stem])[:10 * SR]

    result = find_stem(mix, stem)

    assert result.contained
    assert result.offset_sec == pytest.approx(0.5, abs=0.001)


def test_a_stem_from_elsewhere_is_not_in_the_mix() -> None:
    assert not find_stem(noise(2) + noise(3), noise(1)).contained


def test_still_finds_it_after_mastering() -> None:
    stem = noise(1)
    board = pedalboard.Pedalboard([pedalboard.HighShelfFilter(4000, 5), pedalboard.Compressor(-25, 4)])

    assert find_stem(board(noise(2) + 0.5 * stem, SR), stem).contained


def test_silence_contains_nothing() -> None:
    assert not find_stem(np.zeros(SR, dtype=np.float32), noise(1)).contained
