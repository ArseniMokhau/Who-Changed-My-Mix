"""The approaches that are compared with each other, on small invented numbers (tests only)."""

import json

import numpy as np
import pytest

from classify import SCOPES
from edits import SOURCE_SR
from experiments.compare_approaches import amount_of, exactness, kind_of, true_amount
from experiments.extra_pairs import HARMLESS, UNKNOWN, fade_out, sixteen_bit
from experiments.llm_alone import EXAMPLES, SCHEMA, TYPES, messages_for, names_in, numbers_of
from experiments.rule_list import CONDITIONS, fit_limits, holds
from experiments.unusual import METHODS, fit_unusual
from facts import Fact, Number
from language_model import UnusableAnswerError


def test_a_rule_needs_every_condition() -> None:
    rule = [("fill", ">", 1.0), ("pitch", "<", 0.5)]

    assert holds({"fill": 2.0, "pitch": 0.0}, rule)
    assert not holds({"fill": 2.0, "pitch": 1.0}, rule)
    assert not holds({"fill": 0.5, "pitch": 0.0}, rule)


def test_a_limit_lies_in_the_middle_between_the_examples() -> None:
    clues = [{"cut": v} for v in (0.0, 0.0, 0.2, 1.8, 3.0, 5.0)]

    (name, side, limit), = fit_limits("cut", clues, np.array([False, False, False, True, True, True]))

    assert (name, side) == ("cut", ">")
    assert limit == pytest.approx(1.0)


def test_both_sides_of_a_rule_are_used() -> None:
    clues = [{"replaced": r, "stem_came_or_went": s} for r, s in ((5, 0), (6, 0), (4, 0), (5, 30), (6, 30), (0, 0), (0, 0))]
    right = np.array([True, True, True, False, False, False, False])

    rule = fit_limits("part_replaced", clues, right)

    assert [holds(c, rule) for c in clues] == list(right)


@pytest.mark.parametrize("method", METHODS)
def test_an_unusual_pair_is_flagged_without_an_example_of_it(method: str) -> None:
    rng = np.random.default_rng(0)
    harmless, songs = rng.normal(0, 1, (100, 4)), np.repeat(np.arange(20), 5).astype(str)

    model = fit_unusual(method, harmless, songs)

    assert model.flags(np.full((1, 4), 30.0)).all()
    assert model.flags(rng.normal(0, 1, (400, 4))).mean() < 0.15


def test_the_language_model_gets_the_numbers_but_not_the_answer() -> None:
    sound = {"gain_db": 3.1, "eq_db": 0.2, "squeeze": -0.31, "fill_db": 0.0, "level_db": 3.1}
    report = {"changes": [{"type": "stem_gain", "stem": "vocals", "confidence": 0.99}], "scopes": {"mix": 0.99},
              "regions": {"cuts": [{"at": 10.0, "missing": 4.0}], "different": []},
              "metrics": {"tempo_ratio": 1.05, "pitch_semitones": -0.0, "mix": sound,
                          "stems": {"vocals": {**sound, "share_before_db": -8.0, "share_after_db": -5.0}}}}

    text = numbers_of(report)

    assert "tempo: +5.0 %" in text
    assert "cuts: 4.0 s at 10.0 s" in text
    assert "squeeze 0.31" in text
    assert "stem_gain" not in text
    assert "0.99" not in text
    solved = [{"report": report, "true": [{"type": "cut", "stem": None}]}]
    assert [m["role"] for m in messages_for(report, EXAMPLES, solved)] == ["system", "user", "assistant", "user"]
    assert len(messages_for(report, "meanings", solved)) == 2


def test_the_answer_of_the_language_model_becomes_names() -> None:
    answer = json.dumps({"changes": [{"type": "stem_eq", "stem": "bass"}, {"type": "tempo", "stem": "drums"}]})

    assert names_in(answer) == {"stem_eq:bass", "tempo"}
    with pytest.raises(UnusableAnswerError):
        names_in("no idea")
    assert TYPES.keys() == SCOPES.keys() == CONDITIONS.keys()
    assert SCHEMA["properties"]["changes"]["items"]["properties"]["type"]["enum"] == list(TYPES)


def test_a_list_of_changes_is_right_only_with_the_right_stem() -> None:
    pairs = [{"song": s, "version": "v4", "true": [{"type": "stem_gain", "stem": "bass", "amount": 3.0}]} for s in "abc"]

    result = exactness([{"stem_gain:bass"}, {"stem_gain:drums"}, {"stem_gain:bass", "eq"}], pairs)

    assert result["exactly_right"] == pytest.approx(1 / 3, abs=1e-3)
    assert result["types_exactly_right"] == pytest.approx(2 / 3, abs=1e-3)
    assert (result["correct"], result["complete"]) == (0.5, pytest.approx(2 / 3, abs=1e-3))


def test_kinds_of_pairs() -> None:
    assert kind_of({"version": "harmless-opus-96", "true": []}) == "harmless"
    assert kind_of({"version": "unknown-hiss", "true": [{"type": "unknown-hiss"}]}) == "unknown"
    assert kind_of({"version": "v4", "true": [{"type": "stem_gain"}]}) == "changed"


def test_amounts_of_a_sentence_and_of_the_truth_can_be_compared() -> None:
    slower = Fact("C1", "changes[0]", "tempo", "", numbers=(Number(-5.0, "%"),), direction=-1)
    replaced = Fact("C2", "regions.different[0]", "part_replaced", "", numbers=(Number(8.0, "s"), Number(13.0, "s")))

    assert amount_of(slower) == -5
    assert true_amount({"type": "tempo", "amount": 0.95}) == pytest.approx(-5)
    assert amount_of(replaced) == 5
    assert true_amount({"type": "eq", "amount": "treble -4.5"}) == -4.5


def test_harmless_copies_and_unknown_changes() -> None:
    y = 0.1 * np.sin(np.arange(12 * SOURCE_SR) / 20).astype(np.float32)

    assert np.abs(sixteen_bit(y) - y).max() < 1e-4
    faded = fade_out(y)
    np.testing.assert_array_equal(faded[:2 * SOURCE_SR], y[:2 * SOURCE_SR])
    assert np.abs(faded[-SOURCE_SR // 10:]).max() < 0.002
    assert "opus-96" in HARMLESS["check"] and "opus-96" not in HARMLESS["tune"]
    assert not set(UNKNOWN) & set(SCOPES)
