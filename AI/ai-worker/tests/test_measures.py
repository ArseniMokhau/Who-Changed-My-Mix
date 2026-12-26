"""The measures of one change, on generated sound (synthetic data, tests only)."""

import numpy as np
import pedalboard
import pytest

from measures import SEMITONES, SR, levels, match, measure, usable


@pytest.fixture(scope="module")
def hits() -> np.ndarray:
    """Noise bursts that die away, four per second, some louder than others."""
    rng = np.random.default_rng(0)
    y = np.zeros(12 * SR)
    for start in range(0, len(y) - SR, SR // 2):
        y[start:start + SR // 2] += rng.uniform(0.05, 0.6) * rng.standard_normal(SR // 2) * np.exp(-np.arange(SR // 2) / 3000)
    return (0.3 * y).astype(np.float32)


def change(a: np.ndarray, b: np.ndarray):
    x, y = levels(a), levels(b)
    return measure(*match(x, y, np.arange(len(y), dtype=float), 0.0))


def effect(y: np.ndarray, *plugins: pedalboard.Plugin) -> np.ndarray:
    return pedalboard.Pedalboard(list(plugins))(y, SR)


def test_a_volume_change_is_only_a_gain(hits: np.ndarray) -> None:
    result = change(hits, hits / 2)

    assert result.gain_db == pytest.approx(-6.02, abs=0.05)
    assert result.level_db == pytest.approx(-6.02, abs=0.05)
    assert max(result.eq_db, result.unexplained_db, abs(result.squeeze), abs(result.fill_db)) < 0.05


def test_an_equaliser_shows_in_the_tone_curve(hits: np.ndarray) -> None:
    result = change(hits, effect(hits, pedalboard.HighShelfFilter(4000, 6)))

    high = result.tone_db[SEMITONES > 8000].mean() - result.tone_db[SEMITONES < 1500].mean()
    assert high == pytest.approx(6, abs=0.5)
    assert result.unexplained_db < 0.2


def test_compression_turns_loud_moments_down(hits: np.ndarray) -> None:
    result = change(hits, effect(hits, pedalboard.Compressor(-30, 4, 5, 100)))

    assert result.squeeze < -0.1
    assert result.squeeze_fit < -0.5


def test_reverb_fills_the_gaps(hits: np.ndarray) -> None:
    result = change(hits, effect(hits, pedalboard.Reverb(0.7, wet_level=0.3, dry_level=0.5)))

    assert result.fill_db > 3


def test_undoes_a_pitch_shift() -> None:
    t = np.arange(4 * SR) / SR
    a, b = (levels(0.1 * np.sin(2 * np.pi * hz * t)) for hz in (440, 440 * 2 ** (3 / 12)))

    moved, there = match(a, b, np.arange(len(b), dtype=float), 3.0)

    assert abs(int(moved[50].argmax()) - int(there[50].argmax())) == 0


def test_moments_around_a_cut_are_not_used() -> None:
    kept = np.isfinite(usable(np.arange(430.0), [], [5.0]))

    assert not kept[215]
    assert kept[:180].all()
