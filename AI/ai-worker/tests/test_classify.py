"""Naming changes: which stem, which scope (hand-made measures and generated sound, tests only)."""

from dataclasses import replace

import numpy as np
import pytest

from classify import SCOPES, SEVERAL_RULES, StemChange, classify, load_rules, probability
from compare import Comparison, Cut
from describe import TOO_DIFFERENT, describe
from measures import SEMITONES, SR, Change
from report import report, scopes

STILL = Comparison(tempo_ratio=1.0, pitch_semitones=0.0, gain_db=0.0, eq_db={}, dynamics_ratio=1.0, different=[], cuts=[],
                   similarity=1.0)
FLAT = np.zeros(len(SEMITONES))
NOTHING = Change(level_db=0, gain_db=0, tone_db=FLAT, weight=FLAT + 1, eq_db=0, unexplained_db=0, squeeze=0, squeeze_fit=0,
                 fill_db=0)


def stems(**changes: Change) -> dict[str, StemChange]:
    return {name: StemChange(-6, -6, changes.get(name, NOTHING)) for name in ("drums", "bass", "other", "vocals")}


def test_nothing_changed_nothing_said() -> None:
    assert classify(STILL, NOTHING, stems()) == []


def test_all_stems_quieter_is_mastering() -> None:
    quieter = replace(NOTHING, level_db=-4, gain_db=-4)

    (found,) = classify(STILL, quieter, stems(drums=quieter, bass=quieter, other=quieter, vocals=quieter))

    assert (found.type, found.scope, found.stem, found.amount) == ("gain", "master", None, -4)


def test_one_stem_quieter_is_mixing_and_names_the_stem() -> None:
    mix = replace(NOTHING, level_db=-0.8, unexplained_db=0.6, eq_db=0.5)
    found = classify(STILL, mix, stems(vocals=replace(NOTHING, level_db=-5, gain_db=-5, unexplained_db=0.7, eq_db=0.3)))

    assert ("stem_gain", "mix", "vocals", -5) in [(f.type, f.scope, f.stem, f.amount) for f in found]
    assert {f.stem for f in found} == {"vocals"}


def test_every_type_has_a_rule_for_both_methods() -> None:
    rules = load_rules()

    assert set(rules["with_stems"]) == set(rules["mix_only"]) == set(SCOPES)


def test_the_second_set_has_a_rule_for_every_type() -> None:
    assert set(load_rules(SEVERAL_RULES)["with_stems"]) == set(SCOPES)


def test_several_changes_at_once_are_all_named() -> None:
    """The rules for a single step miss the replaced part here, because so much else is different."""
    much = replace(NOTHING, level_db=-6, gain_db=-6, eq_db=4, tone_db=FLAT + np.linspace(-6, 6, len(FLAT)), unexplained_db=2,
                   squeeze=-0.3, squeeze_fit=-0.3, fill_db=1)
    comparison = replace(STILL, tempo_ratio=1.06, different=[(10.0, 16.0)])
    versions = stems(drums=much, bass=much, other=much, vocals=much)

    one_step = {f.type for f in classify(comparison, much, versions, load_rules()["with_stems"])}
    found = {f.type for f in classify(comparison, much, versions)}

    assert "part_replaced" not in one_step
    assert {"part_replaced", "tempo", "gain", "eq"} <= found


def test_a_stem_is_not_added_and_removed_at_once() -> None:
    never = {"start": -9.0, "weights": {}}
    rules = dict.fromkeys(SCOPES, never) | {"stem_added": {"start": 1.0, "weights": {}}, "stem_removed": {"start": 2.0, "weights": {}}}

    found = classify(STILL, NOTHING, stems(), rules)

    assert [(f.type, f.stem) for f in found] == [("stem_removed", s) for s in ("drums", "bass", "other", "vocals")]


def test_a_rule_turns_clues_into_a_probability() -> None:
    rule = {"start": -2.0, "weights": {"gain": 1.0}}

    assert probability(rule, {"gain": 2.0, "other": 9.0}) == pytest.approx(0.5)
    assert probability(rule, {"gain": 1e9}) == pytest.approx(1.0)


def test_the_report_lists_changes_regions_and_metrics() -> None:
    rng = np.random.default_rng(0)
    y = np.zeros(20 * SR, dtype=np.float32)
    for start in range(0, len(y) - SR, SR // 4):  # plucked notes
        t = np.arange(SR) / SR
        y[start:start + SR] += 0.05 * np.sin(2 * np.pi * 110 * 2 ** (rng.integers(0, 36) / 12) * t) * np.exp(-5 * t)
    shorter = np.concatenate([y[:7 * SR], y[11 * SR:]])

    result = report(y, shorter, with_stems=False)

    assert "cut" in [c["type"] for c in result["changes"]]
    assert result["scopes"]["edit"] > 0.5
    (cut,) = result["regions"]["cuts"]
    assert cut["missing"] == pytest.approx(4, abs=0.1)
    assert result["metrics"]["loudness"]["original"]["lufs"] < 0
    assert result["method"] == "mix_only"


def test_a_scope_is_as_sure_as_its_surest_change() -> None:
    quieter = replace(NOTHING, level_db=-4, gain_db=-4)
    found = classify(STILL, quieter, stems(drums=quieter, bass=quieter, other=quieter, vocals=quieter))

    assert scopes(found) == {"master": found[0].confidence}


def test_two_different_songs_are_not_compared() -> None:
    """Nothing matches here. Before, this ended in a crash."""
    seconds = np.arange(12 * SR) / SR
    clicks = np.sin(2 * np.pi * 330 * seconds) * (seconds % 0.5 < 0.1)
    noise = np.random.default_rng(0).standard_normal(len(seconds)) * (seconds % 0.7 < 0.3)

    found = report((0.2 * clicks).astype(np.float32), (0.05 * noise).astype(np.float32), with_stems=False)

    assert not found["comparable"]
    assert found["changes"] == [] and found["scopes"] == {} and not found["unnamed_change"]
    assert not any(np.isnan(v) for v in found["metrics"]["mix"].values())
    assert describe(found)["text"] == TOO_DIFFERENT


@pytest.mark.parametrize(("measured", "kind", "amount"), [
    ({"tempo_ratio": 1.005}, "tempo", 1.005), ({"tempo_ratio": 0.99}, "tempo", 0.99),
    ({"pitch_semitones": -0.25}, "pitch", -0.25), ({"cuts": [Cut(at=12.0, missing=0.5)]}, "cut", 0.5)])
def test_a_small_change_that_no_rule_names_is_reported_as_measured(measured: dict, kind: str, amount: float) -> None:
    (found,) = classify(replace(STILL, **measured), NOTHING, stems())

    assert (found.type, found.scope, found.amount, found.measured) == (kind, "edit", amount, True)


def test_what_harmless_copies_measure_stays_unnamed() -> None:
    """Up to 0.27 % and 0.1 semitones were measured on tuning songs without a change of tempo or pitch."""
    assert classify(replace(STILL, tempo_ratio=1.0027, pitch_semitones=0.1), NOTHING, stems()) == []


def test_a_change_that_a_rule_names_is_not_named_twice() -> None:
    found = classify(replace(STILL, tempo_ratio=1.1), NOTHING, stems())

    assert [(f.type, f.measured) for f in found] == [("tempo", False)]


def test_a_small_volume_change_is_not_named_directly() -> None:
    """MP3 alone already measures about -0.5 dB."""
    quieter = replace(NOTHING, level_db=-0.5, gain_db=-0.5)

    assert classify(STILL, quieter, stems(drums=quieter, bass=quieter, other=quieter, vocals=quieter)) == []


def test_given_rules_are_tested_alone() -> None:
    never = {key: {"start": -9.0, "weights": {}} for key in SCOPES}

    assert classify(replace(STILL, tempo_ratio=1.01), NOTHING, stems(), never) == []
