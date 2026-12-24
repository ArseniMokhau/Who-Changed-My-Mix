"""The scoring of the study with people, on made-up answers."""

import random

from experiments.usefulness import AUTHORS, judged, make_case, summary

KEY = {"cases": [{"who": "Anna", "what": ["cut"]}, {"who": "Borys", "what": ["eq", "gain"]}]}


def person(number: int, cases: list[dict]) -> dict:
    return {"person": number, "cases": cases}


def case(report: bool, who: str, what: list[str], seconds: int = 60) -> dict:
    return {"report": report, "who": who, "what": what, "sure": 3, "seconds": seconds}


def test_an_answer_is_right_only_when_nothing_is_missing_or_added() -> None:
    first, second = judged(person(1, [case(True, "Anna", ["cut", "tempo"]), case(False, "unknown", ["eq"])]), KEY)

    assert (first["who_right"], first["what_right"], first["correct"], first["complete"]) == (True, False, 0.5, 1.0)
    assert (second["who_right"], second["what_right"], second["correct"], second["complete"]) == (False, False, 1.0, 0.5)


def test_the_summary_compares_with_and_without_reports() -> None:
    right, wrong = case(True, "Anna", ["cut"], 40), case(False, "Anna", ["eq", "gain"], 100)
    rows = [row for n in (1, 2) for row in judged(person(n, [right, wrong]), KEY)]

    table = {r["measure"]: r for r in summary(rows)}

    assert (table["who_right"]["with_report"], table["who_right"]["without"], table["who_right"]["difference"]) == (1.0, 0.0, 1.0)
    assert (table["seconds"]["difference"], table["seconds"]["low"], table["seconds"]["high"]) == (-60.0, -60.0, -60.0)
    assert table["what_right"]["people"] == 2


def test_the_page_does_not_hold_the_right_answers() -> None:
    kinds = {"v4": ["stem_gain"], "v5": ["stem_eq"], "v6": ["eq", "compression", "gain"], "v7": ["cut"], "v8": ["tempo"]}
    report = {"changes": [], "metrics": {"loudness": {"original": {"lufs": -20.0}, "suspect": {"lufs": -20.0}}}}
    reports = {("song", v): {"true": [{"type": t} for t in types], "report": report} for v, types in kinds.items()}

    for seed in range(20):
        shown, right = make_case(seed, "song", reports, {}, random.Random(seed))
        assert set(shown) == {"versions", "who", "what"}
        assert "song" not in str(shown["versions"][0]["sound"])
        assert right["what"] == sorted(kinds[right["versions"][shown["what"] - 1]])
        assert right["who"] in AUTHORS
        assert len({v["author"] for v in shown["versions"][1:]}) == 3  # so "who did it" has one answer
