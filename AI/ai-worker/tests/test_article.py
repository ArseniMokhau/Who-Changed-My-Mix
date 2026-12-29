"""The calculations of the additional measurements for the article."""

import random
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from article.common import drawn_again
from article.engines import differences, share_found
from article.places import moved, overlap
from article.readers import kappa, spread
from article.second_tool import CURVE_HZ, curve_of_sox, recorded_reverb
from article.speed_files import level_of_difference
from article.strength import pair_row, reached, turns, versions, with_reverb
from edits import HELD_OUT_TOOL, SOURCE_SR, sox
from experiments.histories import STEMS, equalise, level_db


def change(kind: str, amount: float, start: float | None = None) -> dict:
    return {"type": kind, "amount": amount, "stem": None, "start": start, "end": start}


def test_a_faster_tempo_brings_a_place_forward() -> None:
    assert moved(12.0, [change("tempo", 1.2)]) == pytest.approx(10.0)
    assert moved(12.0, [change("tempo", 0.8)]) == pytest.approx(15.0)


def test_only_an_earlier_cut_brings_a_place_forward() -> None:
    assert moved(20.0, [change("cut", 5.0, start=10.0)]) == pytest.approx(15.0)
    assert moved(8.0, [change("cut", 5.0, start=10.0)]) == pytest.approx(8.0)
    assert moved(12.0, [change("cut", 5.0, start=10.0)]) == pytest.approx(10.0)  # it was cut out itself


def test_later_changes_are_applied_in_order() -> None:
    assert moved(20.0, [change("cut", 5.0, start=10.0), change("tempo", 1.5)]) == pytest.approx(10.0)
    assert moved(20.0, [change("tempo", 2.0), change("cut", 5.0, start=2.0)]) == pytest.approx(5.0)


def test_other_changes_leave_the_place_alone() -> None:
    assert moved(20.0, [change("pitch", 3), change("gain", -2.0)]) == 20.0


def test_overlap_is_the_shared_time_over_all_time() -> None:
    assert overlap((10, 14), [(12, 16)]) == pytest.approx(2 / 6)
    assert overlap((10, 14), [(10, 14)]) == 1.0
    assert overlap((10, 14), [(10, 12), (13, 15)]) == pytest.approx(3 / 5)
    assert overlap((10, 14), []) == 0.0


def test_ranges_draw_whole_songs() -> None:
    share, low, high = drawn_again([1, 1, 1, 0, 0, 0], ["a", "a", "a", "b", "b", "b"])

    assert (share, low, high) == (0.5, 0.0, 1.0)
    assert drawn_again(np.ones(4), ["a", "a", "b", "b"]) == (1.0, 1.0, 1.0)


def test_kappa_takes_away_the_agreement_by_chance() -> None:
    a, b = [True] * 25 + [False] * 25, [True] * 20 + [False] * 5 + [True] * 10 + [False] * 15

    assert kappa(a, b) == pytest.approx(0.4)  # 70 % agree, 50 % would by chance
    assert kappa(a, a) == 1.0
    assert kappa([True, True], [True, True]) is None


def test_the_sheet_uses_rare_types_first_and_every_report_once() -> None:
    rows = [{"group": "g", "song": "a", "version": str(i), "type": "cut" if i < 2 else "gain"} for i in range(20)]
    rows.append({"group": "g", "song": "a", "version": "0", "type": "gain"})  # a second sentence of the same report
    chosen = spread(rows, 10, random.Random(0))

    assert [r["type"] for r in chosen].count("cut") == 2
    assert len({r["version"] for r in chosen}) == len(chosen) == 10


def test_a_moved_and_quieter_copy_leaves_no_difference() -> None:
    y = np.random.default_rng(0).standard_normal(3 * 44100).astype(np.float32)
    noise = np.random.default_rng(1).standard_normal(len(y)).astype(np.float32)

    assert level_of_difference(y, 0.5 * np.roll(y, 7))[0] < -80
    assert level_of_difference(y, 0.5 * np.roll(y, 7))[2] == pytest.approx(-7, abs=0.01)
    assert level_of_difference(y, y + 0.01 * noise)[0] == pytest.approx(-40, abs=0.5)


def test_every_strength_of_a_song_changes_the_same_stem_and_band() -> None:
    songs = [f"song {i}" for i in range(12)]
    turn = turns(songs)
    y = np.zeros(40 * 44100, dtype=np.float32)
    rows = versions(dict.fromkeys(STEMS, y), y, turn["song 3"])

    assert len(rows) == len({name for name, _, _ in rows}) == 97
    for kind in ("stem_gain", "stem_eq", "stem_reverb"):
        assert len({change["stem"] for _, change, _ in rows if change["type"] == kind}) == 1
    assert sorted(t.stem["stem_gain"] for t in turn.values()) == sorted([*STEMS] * 3)
    assert all(t.stem_band == "bass" for t in turn.values() if t.stem["stem_eq"] == "bass")


def test_the_limit_needs_every_larger_strength_too() -> None:
    assert reached([0.2, 0.95, 0.5, 0.9, 1.0], 0.9) == 3
    assert reached([1.0, 1.0], 0.9) == 0
    assert reached([1.0, 0.8], 0.9) is None


def test_the_reverb_has_the_asked_level() -> None:
    y = (0.1 * np.random.default_rng(0).standard_normal(4 * 44100)).astype(np.float32)

    assert level_db(with_reverb(y, 12) - y) == pytest.approx(level_db(y) - 12, abs=0.1)


def test_a_pair_is_right_only_with_the_right_stem() -> None:
    true = {"type": "stem_gain", "stem": "bass", "amount": 3.0}
    said = {"changes": [{"type": "stem_gain", "stem": "drums", "confidence": 0.9, "amount": 2.0},
                        {"type": "stem_gain", "stem": "bass", "confidence": 0.8, "amount": 2.5}], "changed": 0.2, "comparable": True}
    row = pair_row(true, said)

    assert (row["right"], row["exactly_right"], row["noticed"], row["amount_error"]) == (True, False, True, 0.5)
    nothing = pair_row(true, {"changes": [], "changed": 0.2, "comparable": True})
    assert (nothing["right"], nothing["noticed"], nothing["said_amount"]) == (False, False, "")


def test_the_curve_for_audacity_is_that_of_sox() -> None:
    click = np.zeros(2**17, dtype=np.float32)
    click[1000] = 0.4
    hz, before = np.fft.rfftfreq(len(click), 1 / SOURCE_SR), np.abs(np.fft.rfft(click))

    for kind, db in (("bass", 6.0), ("mid", -4.0), ("treble", -5.0)):
        after = np.abs(np.fft.rfft(equalise(click, HELD_OUT_TOOL, kind, db)))
        assert np.interp(CURVE_HZ, hz, 20 * np.log10(after / before)) == pytest.approx(curve_of_sox(kind, db), abs=0.01)


def test_the_share_found_keeps_to_the_allowed_false_alarms() -> None:
    unedited, edited = np.arange(100) / 100, np.array([0.5, 0.94, 0.96, 0.985, 1.0])
    ones = np.ones(100)

    assert share_found(edited, unedited, 0.05, np.ones(5), ones) == pytest.approx(3 / 5)  # the limit is 0.94
    assert share_found(edited, unedited, 0.01, np.ones(5), ones) == pytest.approx(2 / 5)  # 0.98
    assert share_found(np.full(5, 0.99), np.full(100, 0.99), 0.05, np.ones(5), ones) == 0.0


def test_a_difference_keeps_its_group_and_its_range() -> None:
    draws = np.linspace(-1, 3, 101).reshape(-1, 1, 1)
    assert differences([{"engine": "sox"}], ("rank",), np.array([[1.0]]), draws) == [
        {"engine": "sox", "rank": 1.0, "rank_low95": -0.9, "rank_high95": 2.9}]


def test_the_recorded_echo_is_heard_as_loud_as_the_reverb_of_sox(tmp_path: Path) -> None:
    dry = np.random.default_rng(0).normal(0, 0.05, SOURCE_SR).astype(np.float32)
    echo = np.zeros(SOURCE_SR // 2, np.float32)
    echo[[2000, 9000]] = 0.5, 0.2
    sf.write(tmp_path / "echo.wav", echo, SOURCE_SR, subtype="FLOAT")
    wet = recorded_reverb(dry, 0.5, tmp_path / "echo.wav") - dry
    of_sox = sox(dry, SOURCE_SR, "reverb", "-w", "50", "50", "50")[:len(dry)]
    assert level_db(wet) == pytest.approx(level_db(of_sox), abs=0.1)
