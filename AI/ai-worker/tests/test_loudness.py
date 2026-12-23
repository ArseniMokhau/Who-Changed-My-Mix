"""The loudness meter, compared with FFmpeg's on generated sound (synthetic data, tests only)."""

import re
import subprocess

import numpy as np
import pytest

from loudness import crest_factor, loudness, loudness_range


def noise(sr: int, seconds: int = 20) -> np.ndarray:
    """Louder and quieter parts, so that the gates matter."""
    t = np.arange(seconds * sr) / sr
    parts = np.where(t < 8, 1.0, np.where(t < 14, 0.3, 0.02))
    return (0.1 * parts * np.random.default_rng(0).standard_normal(len(t))).astype(np.float32)


@pytest.mark.parametrize("sr", [22050, 44100, 48000])
def test_agrees_with_ffmpeg(sr: int) -> None:
    y = noise(sr)
    log = subprocess.run(["ffmpeg", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", "-af", "ebur128", "-f", "null", "-"],
                         input=y.tobytes(), capture_output=True, check=True).stderr.decode(errors="replace")
    summary = log[log.rindex("Summary:"):]
    expected, expected_range = (float(re.search(rf"{key}:\s+(-?[\d.]+)", summary)[1]) for key in ("I", "LRA"))

    assert loudness(y, sr) == pytest.approx(expected, abs=0.15)
    assert loudness_range(y, sr) == pytest.approx(expected_range, abs=0.5)


def test_half_the_level_is_six_lu_less() -> None:
    y = noise(44100)

    assert loudness(y / 2, 44100) == pytest.approx(loudness(y, 44100) - 6.02, abs=0.05)


def test_silence_and_very_short_sounds_do_not_fail() -> None:
    assert loudness(np.zeros(44100), 44100) == -70
    assert loudness_range(np.zeros(100), 44100) == 0


def test_crest_factor_of_a_sine_is_three_db() -> None:
    assert crest_factor(np.sin(np.linspace(0, 200 * np.pi, 44100))) == pytest.approx(3.01, abs=0.01)
