"""The experiment bench and the ideas of single versions, on generated sound."""

import json
from pathlib import Path

import numpy as np
import pytest
import torch

from edits import SOURCE_SR, Step, apply_steps
from experiments import lab
from experiments.history.v4_phase.phase import phase_views
from experiments.history.v5_engines import engines
from model import SR


def tone(hz: float, seconds: float, sr: int) -> np.ndarray:
    return (0.4 * np.sin(2 * np.pi * hz * np.arange(int(seconds * sr)) / sr)).astype(np.float32)


def test_validation_counts_excerpts_and_exact_answers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lab, "CHECK_SETS", {"val": ""})
    excerpts = [[], [{"kind": "time_stretch", "tool": "ffmpeg"}], [{"kind": "echo", "tool": "generated"}]]
    lines = ["steps", *('"' + json.dumps(e).replace('"', '""') + '"' for e in excerpts for _ in range(3))]
    (tmp_path / "val.csv").write_text("\n".join(lines), encoding="utf-8")
    flags = {"val": np.array([[False] * 3, [False, True, False], [True, False, False]])}

    rows = {r["group"]: (r["excerpts"], r["flagged"], r["right_edits"]) for r in lab.validation_rows(flags, tmp_path)}

    assert rows["unedited"] == (2, 0.5, 0.5)  # an echo is not an edit
    assert rows["time_stretch, ffmpeg"] == (1, 1.0, 0.0)  # found, but called a pitch shift


def test_an_excerpt_gets_the_mean_of_its_clips() -> None:
    clips = np.array([[0.9, 0, 0], [0.9, 0, 0], [0.0, 0, 0], [0.9, 0, 0], [0.1, 0, 0], [0.1, 0, 0]])

    assert lab.excerpt_flags(clips).any(axis=1).tolist() == [True, False]


def test_the_phase_picture_shows_where_a_tone_was_cut() -> None:
    steady = tone(445, 3, SR)
    cut = steady.copy()
    cut[33000:] = np.roll(steady, 17)[33000:]

    breaks = [phase_views(torch.from_numpy(y)[None])[0, 0, :, 5:-5].abs().mean(dim=0) for y in (steady, cut)]

    assert abs(int(breaks[1].argmax()) + 5 - 33000 // 128) <= 3
    assert breaks[1].max() > 5 * breaks[0].max()


@pytest.mark.parametrize("tool", ["signalsmith", "rubberband_r2"])
def test_the_extra_engines_change_length_or_pitch_but_not_both(tool: str) -> None:
    y = tone(440, 3, SOURCE_SR)
    faster = apply_steps(y, SOURCE_SR, [Step("time_stretch", 1.25, tool)])
    higher = apply_steps(y, SOURCE_SR, [Step("pitch_shift", 12, tool)])

    assert tool in engines.TOOLS
    assert len(faster) == pytest.approx(len(y) / 1.25, rel=0.02)
    assert len(higher) == pytest.approx(len(y), rel=0.02)
    for out, hz in ((faster, 440), (higher, 880)):
        middle = out[len(out) // 4:3 * len(out) // 4]
        peak = np.abs(np.fft.rfft(middle * np.hanning(len(middle)))).argmax() * SOURCE_SR / len(middle)
        assert peak == pytest.approx(hz, rel=0.01)
