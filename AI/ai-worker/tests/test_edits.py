"""The edit generator, checked on generated tones (synthetic data, tests only)."""

import numpy as np
import pytest

import edits
from edits import SOURCE_SR, Step, apply_steps

TOOLS = (*edits.TRAIN_TOOLS, edits.HELD_OUT_TOOL)
SECONDS = 3.0
TONE_HZ = 440.0


@pytest.fixture(scope="module")
def tone() -> np.ndarray:
    t = np.arange(int(SECONDS * SOURCE_SR)) / SOURCE_SR
    return (0.5 * np.sin(2 * np.pi * TONE_HZ * t)).astype(np.float32)


def seconds(y: np.ndarray) -> float:
    return len(y) / SOURCE_SR


def peak_hz(y: np.ndarray) -> float:
    middle = y[len(y) // 4: 3 * len(y) // 4]
    spectrum = np.abs(np.fft.rfft(middle * np.hanning(len(middle)), n=8 * len(middle)))
    return float(spectrum.argmax() * SOURCE_SR / (8 * len(middle)))


@pytest.mark.parametrize("tool", TOOLS)
def test_time_stretch_changes_length_but_not_pitch(tone: np.ndarray, tool: str) -> None:
    y = apply_steps(tone, SOURCE_SR, [Step("time_stretch", 1.25, tool)])

    assert seconds(y) == pytest.approx(SECONDS / 1.25, abs=0.1)
    assert peak_hz(y) == pytest.approx(TONE_HZ, rel=0.01)


@pytest.mark.parametrize("tool", TOOLS)
def test_pitch_shift_changes_pitch_but_not_length(tone: np.ndarray, tool: str) -> None:
    y = apply_steps(tone, SOURCE_SR, [Step("pitch_shift", 3, tool)])

    assert seconds(y) == pytest.approx(SECONDS, abs=0.1)
    assert peak_hz(y) == pytest.approx(TONE_HZ * 2 ** (3 / 12), rel=0.01)


@pytest.mark.parametrize("tool", (*edits.RESAMPLERS, edits.HELD_OUT_TOOL))
def test_resample_changes_length_and_pitch_together(tone: np.ndarray, tool: str) -> None:
    y = apply_steps(tone, SOURCE_SR, [Step("resample", 0.8, tool)])

    assert seconds(y) == pytest.approx(SECONDS / 0.8, abs=0.1)
    assert peak_hz(y) == pytest.approx(TONE_HZ * 0.8, rel=0.01)


def test_loud_audio_is_not_clipped_by_external_tools(tone: np.ndarray) -> None:
    y = apply_steps(tone * 3, SOURCE_SR, [Step("resample", 0.8, "sox")])

    assert np.abs(y).max() == pytest.approx(1.5, abs=0.05)


@pytest.mark.parametrize("step", [Step("mp3", 128), Step("reverb", 0.5), Step("echo", 5), *(Step("convert", 48000, r) for r in edits.RESAMPLERS), *(Step("mix", m) for m in edits.MIXES)])
def test_other_edits_keep_tempo_and_pitch(tone: np.ndarray, step: Step) -> None:
    y = apply_steps(tone, SOURCE_SR, [step])

    assert seconds(y) == pytest.approx(SECONDS, abs=0.1)
    assert peak_hz(y) == pytest.approx(TONE_HZ, rel=0.01)


@pytest.mark.parametrize("tool", edits.WSOLA)
@pytest.mark.parametrize("rate", [1 / 1.5, 1.5])
def test_wsola_keeps_the_pitch_at_the_largest_speed_changes(tone: np.ndarray, tool: str, rate: float) -> None:
    y = apply_steps(tone, SOURCE_SR, [Step("time_stretch", rate, tool)])

    assert seconds(y) == pytest.approx(SECONDS / rate, rel=0.05)
    assert peak_hz(y) == pytest.approx(TONE_HZ, rel=0.01)


def test_echoes_repeat_for_a_seed_and_reach_strong_ones() -> None:
    echoes = [edits.make_echo(seed) for seed in range(40)]
    loudness = [10 * np.log10(np.sum(e[1:] ** 2) / e[0] ** 2) for e in echoes]

    assert np.array_equal(echoes[3], edits.make_echo(3))
    assert min(loudness) < 0 and max(loudness) > 15


def test_unknown_edits_are_rejected(tone: np.ndarray) -> None:
    with pytest.raises(ValueError, match="Unknown edit"):
        apply_steps(tone, SOURCE_SR, [Step("reverse", 1)])
