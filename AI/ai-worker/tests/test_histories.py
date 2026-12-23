"""The version histories, checked on generated sounds (synthetic data, tests only)."""

import numpy as np
import pytest

from edits import SOURCE_SR
from experiments.histories import EXCERPT_SEC, STEMS, Entry, busiest_part, compress, level_db, make_history, songs_of

Versions = list[tuple[Entry, np.ndarray]]


@pytest.fixture(scope="module")
def stems() -> dict[str, np.ndarray]:
    t = np.arange(24 * SOURCE_SR) / SOURCE_SR
    pulse = 0.5 + 0.5 * np.sin(2 * np.pi * t)
    return {name: (0.05 * pulse * np.sin(2 * np.pi * hz * t)).astype(np.float32)
            for name, hz in zip(STEMS, (3000, 80, 500, 900), strict=True)}


@pytest.fixture(scope="module")
def history(stems: dict[str, np.ndarray]) -> Versions:
    return make_history(stems, stems["other"], "song", "sox")


def test_every_version_names_its_parent_and_changes(history: Versions) -> None:
    ids = [entry.id for entry, _ in history]

    assert len(set(ids)) == len(ids)
    for i, (entry, _) in enumerate(history):
        assert entry.parent is None if i == 0 else entry.parent in ids[:i]
    assert [e.id for e, _ in history if not e.changes] == ["v1", "v3-mp3", "v3-same"]
    assert {c.type for c in history[5][0].changes} == {"eq", "compression", "gain"}


def test_the_audio_fits_the_list_of_changes(stems: dict[str, np.ndarray], history: Versions) -> None:
    by_id = {e.id: (e, y) for e, y in history}
    full = by_id["v3"][1]

    (cut,), shorter = by_id["v3-cut"][0].changes, by_id["v3-cut"][1]
    assert (len(full) - len(shorter)) / SOURCE_SR == pytest.approx(cut.amount, abs=0.02)
    (gain,), louder = by_id["v3-gain"][0].changes, by_id["v3-gain"][1]
    assert level_db(louder) - level_db(full) == pytest.approx(gain.amount, abs=0.01)
    np.testing.assert_allclose(full, sum(stems.values()), atol=1e-6)


def test_a_history_can_be_made_again(stems: dict[str, np.ndarray], history: Versions) -> None:
    again = make_history(stems, stems["other"], "song", "sox")

    assert [e for e, _ in again] == [e for e, _ in history]


def test_a_song_with_a_silent_stem_is_left_out() -> None:
    sound = 0.1 * np.random.default_rng(0).standard_normal((EXCERPT_SEC + 5) * SOURCE_SR).astype(np.float32)
    stems = {name: sound for name in STEMS}

    assert busiest_part(stems) is not None
    assert busiest_part({**stems, "vocals": np.zeros_like(sound)}) is None


@pytest.mark.parametrize("tool", ["pedalboard", "sox"])
def test_compression_keeps_the_level_but_not_the_peaks(tool: str) -> None:
    t = np.arange(4 * SOURCE_SR) / SOURCE_SR
    y = (0.2 * np.sin(2 * np.pi * 440 * t) * np.where(t % 1 < 0.5, 1.0, 0.2)).astype(np.float32)

    out = compress(y, tool, 12, 4)

    assert level_db(out) == pytest.approx(level_db(y), abs=0.01)
    assert np.percentile(np.abs(out), 95) < np.percentile(np.abs(y), 95)


def test_no_song_is_in_two_parts(tmp_path) -> None:
    (tmp_path / "test").mkdir()
    for i in range(50):
        (tmp_path / "test" / f"{i}.stem.mp4").touch()

    check, final = songs_of("check", tmp_path), songs_of("final", tmp_path)

    assert len(check) == len(final) == 25
    assert not set(check) & set(final)


def test_a_silent_intro_is_not_chosen() -> None:
    sound = 0.1 * np.random.default_rng(0).standard_normal((2 * EXCERPT_SEC + 5) * SOURCE_SR).astype(np.float32)
    sound[:(EXCERPT_SEC + 1) * SOURCE_SR] = 0

    parts = busiest_part({"drums": sound, "bass": 0.5 * sound})

    assert parts is not None and np.isfinite(parts["bass"]).all() and level_db(parts["bass"]) > -60
