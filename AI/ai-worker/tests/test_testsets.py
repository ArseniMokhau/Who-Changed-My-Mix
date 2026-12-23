"""The test sets, checked on generated sound."""

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from edits import HELD_OUT_TOOL, SOURCE_SR, TRAIN_TOOLS, Step, in_room, load_echo
from experiments import evaluate
from experiments.audacity import TOOL as AUDACITY
from experiments.audacity import effect
from experiments.build_testsets import DEVELOPMENT, FINAL, conditions
from model import EDITS


@pytest.mark.parametrize("collection", [DEVELOPMENT, FINAL])
def test_rooms_are_not_an_edit(collection) -> None:
    rooms = [steps for test_set, _, steps in conditions(collection) if test_set == "rooms"]

    assert any(not {s.kind for s in steps} & set(EDITS) for steps in rooms)
    assert all(s.kind != "room" for steps in rooms for s in steps[1:])  # the room comes first, as in a live recording


def test_both_collections_have_two_tools_that_training_never_uses() -> None:
    for collection in (DEVELOPMENT, FINAL):
        tools = {s.tool for _, _, steps in conditions(collection) for s in steps if s.kind in EDITS}
        assert {HELD_OUT_TOOL, AUDACITY} <= tools
    assert not {HELD_OUT_TOOL, AUDACITY} & set(TRAIN_TOOLS)


def test_the_final_set_shares_no_songs_files_or_rooms_with_the_development_set() -> None:
    assert FINAL.songs != DEVELOPMENT.songs and FINAL.files != DEVELOPMENT.files and FINAL.table != DEVELOPMENT.table
    assert not set(FINAL.rooms.values()) & set(DEVELOPMENT.rooms.values())


def test_condition_names_are_unique_within_a_set() -> None:
    for collection in (DEVELOPMENT, FINAL):
        names = [(test_set, name) for test_set, name, _ in conditions(collection)]
        assert len(names) == len(set(names))


def test_a_room_keeps_length_and_loudness() -> None:
    y = np.random.default_rng(0).normal(0, 0.1, 44100).astype(np.float32)
    echo = np.zeros(20000, dtype=np.float32)
    echo[[0, 9000]] = 1.0, 0.5

    out = in_room(y, echo)

    assert out.shape == y.shape
    assert np.isclose(out.std(), y.std(), rtol=0.01)
    assert np.corrcoef(out[9000:], y[:-9000])[0, 1] > 0.3


def test_an_echo_with_several_channels_gives_the_first_one(tmp_path: Path) -> None:
    channels = np.zeros((4800, 4), dtype=np.float32)
    channels[100, 0], channels[100, 1] = 0.5, -0.5
    sf.write(tmp_path / "echo.wav", channels, 48000)

    echo = load_echo(tmp_path / "echo.wav")

    assert len(echo) == round(4800 * SOURCE_SR / 48000)
    assert echo.max() > 0.3


def test_audacity_effects_take_percentages() -> None:
    assert effect(Step("time_stretch", 1.25, AUDACITY)) == "ChangeTempo: Percentage=25.0000 SBSMS=0"
    assert effect(Step("pitch_shift", 12, AUDACITY)) == "ChangePitch: Percentage=100.0000 SBSMS=0"
    assert effect(Step("resample", 0.8, AUDACITY)) == "ChangeSpeedAndPitch: Percentage=-20.0000"


def test_the_final_set_answers_only_once_per_model(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(evaluate, "FINAL_PREDICTIONS", tmp_path)

    assert evaluate.prediction_file("v3_seed0", final=True) == tmp_path / "v3_seed0.csv"
    (tmp_path / "v3_seed0.csv").touch()
    with pytest.raises(SystemExit, match="already"):
        evaluate.prediction_file("v3_seed0", final=True)


def test_a_changed_final_file_is_noticed(tmp_path: Path) -> None:
    sf.write(tmp_path / "a.wav", np.zeros(100), 22050, subtype="FLOAT")
    row = {"file": "a.wav", "sha256": "0" * 64}

    with pytest.raises(ValueError, match="changed"):
        evaluate.read_audio(tmp_path, row)
