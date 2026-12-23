"""The comparison of two files, on generated notes (synthetic data, tests only)."""

import numpy as np
import pytest

from compare import SR, compare
from edits import Step, apply_steps


def melody(seed: int, seconds: float = 16.0) -> np.ndarray:
    """Random plucked notes, a new one every quarter of a second."""
    rng = np.random.default_rng(seed)
    y = np.zeros(int(seconds * SR))
    for start in range(0, len(y) - SR, SR // 4):
        t = np.arange(SR) / SR
        hz = 110 * 2 ** (rng.integers(0, 36) / 12)
        note = sum(np.sin(2 * np.pi * hz * k * t) / k for k in range(1, 6))
        y[start:start + SR] += rng.uniform(0.3, 1.0) * note * np.exp(-5 * t)
    return (0.3 * y / np.abs(y).max()).astype(np.float32)


@pytest.fixture(scope="module")
def original() -> np.ndarray:
    return melody(1)


def test_the_same_file_has_no_changes(original: np.ndarray) -> None:
    result = compare(original, original)

    assert result.tempo_ratio == pytest.approx(1.0, abs=0.001)
    assert result.pitch_semitones == pytest.approx(0.0, abs=0.05)
    assert result.gain_db == pytest.approx(0.0, abs=0.1)
    assert result.different == []


@pytest.mark.parametrize(("step", "tempo", "pitch"), [
    (Step("time_stretch", 1.25), 1.25, 0.0),
    (Step("pitch_shift", -3), 1.0, -3.0),
    (Step("resample", 0.8), 0.8, 12 * np.log2(0.8)),
])
def test_estimates_a_known_edit(original: np.ndarray, step: Step, tempo: float, pitch: float) -> None:
    result = compare(original, apply_steps(original, SR, [step]))

    assert result.tempo_ratio == pytest.approx(tempo, abs=0.01)
    assert result.pitch_semitones == pytest.approx(pitch, abs=0.1)


def test_estimates_a_volume_change(original: np.ndarray) -> None:
    assert compare(original, original * 0.5).gain_db == pytest.approx(-6.02, abs=0.1)


def test_marks_a_replaced_part(original: np.ndarray) -> None:
    suspect = original.copy()
    suspect[6 * SR:10 * SR] = melody(2)[6 * SR:10 * SR]

    (span,) = compare(original, suspect).different

    assert span == pytest.approx((6.0, 10.0), abs=0.7)


def test_a_cut_is_not_a_tempo_change(original: np.ndarray) -> None:
    result = compare(original, np.concatenate([original[:6 * SR], original[9 * SR:]]))

    assert result.tempo_ratio == pytest.approx(1.0, abs=0.001)
    assert result.different == []
    (cut,) = result.cuts
    assert (cut.at, cut.missing) == pytest.approx((6.0, 3.0), abs=0.4)


def test_a_repeated_part_makes_the_suspect_longer(original: np.ndarray) -> None:
    result = compare(original, np.concatenate([original[:9 * SR], original[5 * SR:]]))

    assert result.tempo_ratio == pytest.approx(1.0, abs=0.001)
    assert [round(c.missing) for c in result.cuts] == [-4]


def test_a_part_of_the_original_is_cut_at_both_ends(original: np.ndarray) -> None:
    cuts = compare(original, original[2 * SR:13 * SR]).cuts

    assert [c.missing for c in cuts] == pytest.approx([2.0, 3.0], abs=0.1)


def test_a_part_pasted_over_another_is_replaced_and_not_cut(original: np.ndarray) -> None:
    suspect = original.copy()
    suspect[:4 * SR] = original[9 * SR:13 * SR]

    result = compare(original, suspect)

    assert result.cuts == []
    assert result.different == [pytest.approx((0.0, 4.0), abs=0.5)]
