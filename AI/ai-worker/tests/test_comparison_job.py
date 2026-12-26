"""The jobs of a comparison, with short generated sounds and without a language model (tests only)."""

import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from changed import chance_of_change
from classify import StemChange
from compare import Comparison
from comparison_job import check_answer, run_comparison_job
from measures import SR, levels, measure

SECONDS = 12


@pytest.fixture(scope="module")
def files(tmp_path_factory: pytest.TempPathFactory) -> dict[str, str]:
    folder = tmp_path_factory.mktemp("audio")
    rng = np.random.default_rng(0)
    notes = [np.sin(2 * np.pi * hz * np.arange(SR // 4) / SR) * np.linspace(1, 0.1, SR // 4)
             for hz in rng.choice([110, 165, 220, 330, 440, 660, 880, 1760], 4 * SECONDS)]
    song = 0.1 * np.concatenate(notes) + 0.005 * rng.standard_normal(SECONDS * SR)
    for name, y in (("original", song), ("louder", 2 * song)):
        sf.write(folder / f"{name}.wav", y, SR, subtype="PCM_24")
    return {name: str(folder / f"{name}.wav") for name in ("original", "louder")}


def run(job: dict, with_stems: bool = False) -> list[tuple[str, dict]]:
    sent: list[tuple[str, dict]] = []
    run_comparison_job(job, with_stems, lambda part, payload: sent.append((part, payload)))
    return sent


def test_a_comparison_comes_with_a_text_and_a_question(files: dict[str, str]) -> None:
    [(part, answer)] = run({"kind": "compare", "originalPath": files["original"], "suspectPath": files["louder"]})

    assert (part, answer["status"]) == ("result", "completed")
    [change] = [c for c in answer["report"]["changes"] if c["type"] == "gain"]
    assert change["amount"] == pytest.approx(6.0, abs=0.2)
    assert "louder" in answer["text"]["text"]
    assert {s["written_by"] for s in answer["text"]["sentences"]} == {"template"}
    assert answer["question"]["schema"]["required"]
    json.dumps(answer)


def test_the_same_file_twice_leaves_nothing_to_ask(files: dict[str, str]) -> None:
    [(_, answer)] = run({"kind": "compare", "originalPath": files["original"], "suspectPath": files["original"]})

    assert answer["report"]["changes"] == []
    assert answer["question"] is None


def test_a_missing_file_is_reported(tmp_path: Path) -> None:
    missing = str(tmp_path / "missing.wav")

    [(part, answer)] = run({"kind": "compare", "originalPath": missing, "suspectPath": missing})

    assert (part, answer["status"]) == ("result", "failed")
    assert "log" in answer["error"] and "missing.wav" not in answer["error"]


def test_the_answer_of_the_language_model_is_checked(files: dict[str, str]) -> None:
    [(_, first)] = run({"kind": "compare", "originalPath": files["original"], "suspectPath": files["louder"]})
    facts = first["question"]["schema"]["required"]
    invented = json.dumps(dict.fromkeys(facts, "A guitar solo was added."))

    [(part, answer)] = run({"kind": "text", "report": first["report"], "answer": invented})

    assert part == "text"
    assert "guitar" not in answer["text"]["text"]
    assert len(answer["text"]["rejected"]) == len(facts)
    unreadable = check_answer({"report": first["report"], "answer": "no JSON"})
    assert unreadable["text"]["text"] == first["text"]["text"]
    assert unreadable["text"]["error"]


def test_a_change_is_noticed_and_an_identical_file_is_not() -> None:
    rng = np.random.default_rng(1)
    table = levels(0.1 * rng.standard_normal(10 * SR))
    comparison = Comparison(1.0, 0.0, 0.0, {}, 1.0, [], [], 1.0)

    def chance(after: np.ndarray) -> float | None:
        change = measure(table, after)
        return chance_of_change(comparison, change, {n: StemChange(-6.0, -6.0, change) for n in ("drums", "bass", "other", "vocals")})

    same, brighter = chance(table), chance(table + np.linspace(-6, 6, table.shape[1]))
    assert same is not None and same < 0.5
    assert brighter is not None and brighter > 0.5
    assert chance_of_change(comparison, measure(table, table), {}) is None
