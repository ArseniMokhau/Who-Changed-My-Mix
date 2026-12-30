"""Facts, the check of a text against them, and the text that comes out (hand-made report, fake language model)."""

import json

import pytest
import requests

from check_text import Sentence, problems
from classify import SCOPES
from describe import NOTHING, UNNAMED, describe, messages_for, schema_for
from facts import facts_of
from language_model import Answer, LanguageModelError, LlmSettings, ask, load_llm_settings

SETTINGS = LlmSettings("http://test", "gemma3:4b", 5)


def change(kind: str, amount: float | None = None, stem: str | None = None, confidence: float = 0.99,
           detail: str | None = None) -> dict:
    return {"type": kind, "scope": SCOPES[kind], "confidence": confidence, "stem": stem, "amount": amount, "detail": detail}


def report_with(*changes: dict, cuts: tuple = (), different: tuple = (), after: float = -20.0) -> dict:
    return {"changes": list(changes), "regions": {"cuts": list(cuts), "different": list(different)},
            "metrics": {"loudness": {"original": {"lufs": -20.0}, "suspect": {"lufs": after}}}}


VOCALS = report_with(change("stem_gain", 3.3, "vocals"))
EVERYTHING = report_with(
    change("stem_gain", -3.3, "drums", 0.7), change("stem_eq", 6.1, "bass", detail="strongest around 120 Hz"),
    change("stem_reverb", stem="other"), change("stem_added", stem="vocals"), change("stem_removed", stem="bass"),
    change("cut", 5.0), change("part_replaced", 5.0), change("tempo", 0.95), change("pitch", 2.0), change("gain", 4.0),
    change("eq", -4.4, detail="strongest around 5270 Hz", confidence=0.6), change("compression"), change("reverb"),
    cuts=({"at": 12.4, "missing": 5.0}, {"at": 20.0, "missing": -2.0}), different=({"start": 8.0, "end": 13.0},), after=-16.2)


def answers(**sentences: str):
    text = json.dumps(sentences)
    return lambda messages, schema: Answer(text, 0, 0, 0)


def test_every_fixed_sentence_passes_the_check() -> None:
    facts = facts_of(EVERYTHING)

    assert {f.type for f in facts} == {*SCOPES, "loudness"}
    assert {f.sentence: problems(Sentence(f.sentence, f.id), facts) for f in facts} == {f.sentence: [] for f in facts}


def test_fixed_sentences_say_what_the_report_says() -> None:
    text = describe(EVERYTHING)["text"]

    for part in ("Probably the drums were made 3.3 dB quieter.", "A part of 5.0 s was cut out at 0:12.", "A part of 2.0 s was added at 0:20.",
                 "The part from 8.0 s to 13.0 s was replaced", "The tempo was made 5.0 % slower.", "from -20.0 LUFS to -16.2 LUFS"):
        assert part in text


def test_a_stem_nobody_can_name_is_one_of_the_stems() -> None:
    assert describe(report_with(change("stem_added")))["text"] == "One of the stems was added."


@pytest.mark.parametrize("text", [
    "The vocals were made 3.3 dB louder.", "The volume of the vocals increased by 3 dB.", "The vocals got +3.3 dB of gain."])
def test_true_sentences_pass(text: str) -> None:
    assert problems(Sentence(text, "C1"), facts_of(VOCALS)) == []


@pytest.mark.parametrize(("text", "why"), [
    ("The vocals were made 4.3 dB louder.", "number"),
    ("The vocals were made 3.3 seconds louder.", "number"),
    ("The vocals were made three dB louder.", "number"),
    ("The vocals were made 3.3 dB quieter.", "direction"),
    ("The vocals were changed in volume by 3.3 dB.", "direction"),
    ("The drums were made 3.3 dB louder.", "drums"),
    ("The vocals were made 3.3 dB louder with more reverb.", "reverb"),
    ("The vocals were made 3.3 dB louder to make them clearer.", "opinion"),
    ("The vocals were made 3.3 dB louder and the guitar too.", "guitar"),
    ("The vocals were made 3.3 dB louder, the pitch was not changed.", "denies"),
    ("The vocals were made louder.", "how much"),
    ("One stem was made 3.3 dB louder.", "stem"),
])
def test_false_or_unsupported_sentences_fail(text: str, why: str) -> None:
    assert any(why in p for p in problems(Sentence(text, "C1"), facts_of(VOCALS)))


@pytest.mark.parametrize(("source", "text", "why"), [
    ("M1", "The loudness of the mix went up by -16.2 LUFS.", "level"),
    ("C7.1", "A part was replaced, extending the duration from 8.0 seconds to 13.0 seconds.", "extending"),
    ("C7.1", "The section from 8.0 s to 13.0 s was replaced with a different part of the song.", "where the new part comes from"),
    ("C4", "Something was added to the vocals.", "the stem itself"),
    ("C10", "The whole mix was probably made 4.0 dB louder.", "doubt"),
])
def test_mistakes_a_language_model_really_made_fail(source: str, text: str, why: str) -> None:
    assert any(why in p for p in problems(Sentence(text, source), facts_of(EVERYTHING)))


@pytest.mark.parametrize("text", [
    "A part of 5.0 s was cut out at 0:12.", "A part lasting 5 seconds was cut out at 12.4 s.", "At 0:12, 5.0 s were cut out."])
def test_a_cut_with_its_length_and_place_passes(text: str) -> None:
    assert problems(Sentence(text, "C6.1"), facts_of(EVERYTHING)) == []


@pytest.mark.parametrize(("text", "why"), [
    ("A part at 12.4 s was cut out by 5.0 s.", "length of the cut"),
    ("A part was cut out at 0:12 by about 5 s.", "length of the cut"),
    ("A part of 5.0 s was cut out at 0:13.", "0:13"),
    ("A part of 0:05 was cut out at 12.4 s.", "0:05"),
    ("A part of the track at 0:12 was cut out.", "how long"),
    ("A part of 5.0 s was cut out.", "where"),
])
def test_an_unclear_or_wrong_cut_fails(text: str, why: str) -> None:
    """Two readers did not know what "by 5.0 s" means."""
    assert any(why in p for p in problems(Sentence(text, "C6.1"), facts_of(EVERYTHING)))


def test_an_unclear_cut_becomes_the_fixed_sentence() -> None:
    report = report_with(change("cut", 4.9), cuts=({"at": 72.4, "missing": 4.9},))

    result = describe(report, answers(**{"C1.1": "A part was cut out at 1:12 by 4.9 s."}))

    assert result["text"] == "A part of 4.9 s was cut out at 1:12."
    assert result["sentences"][0]["written_by"] == "template"


def test_the_model_gets_clear_words_for_cuts_and_stems() -> None:
    asked = messages_for(facts_of(EVERYTHING))[1]["content"]

    for part in ("a part of 5.0 s was cut out", '"at": "0:12"', "a part of 2.0 s was added", "the volume of the drums",
                 '"what": "the tone of the bass"', '"with": "an equaliser"', "the tempo of the whole mix"):
        assert part in asked


def test_a_cut_without_a_place_can_still_be_asked_about() -> None:
    assert '"what": "a part was cut out"' in messages_for(facts_of(report_with(change("cut", 5.0))))[1]["content"]


def test_a_sentence_needs_a_fact_that_exists() -> None:
    assert problems(Sentence("The vocals were made 3.3 dB louder.", "C9"), facts_of(VOCALS)) == ["belongs to no fact"]


def test_the_doubt_of_the_report_is_added_to_every_sentence() -> None:
    report = report_with(change("compression", confidence=0.6))

    assert describe(report)["text"] == "Probably the whole mix was compressed."
    assert describe(report, answers(C1="The mix was compressed."))["text"] == "Probably the mix was compressed."


def test_a_sentence_about_another_change_fails() -> None:
    facts = facts_of(report_with(change("stem_gain", 3.0, "vocals"), change("stem_gain", 5.0, "drums")))

    assert problems(Sentence("The vocals were made 5.0 dB louder.", "C1"), facts)
    assert problems(Sentence("The drums were made 5.0 dB louder.", "C1"), facts)


def test_good_sentences_stay_and_bad_ones_are_replaced() -> None:
    report = report_with(change("stem_gain", 3.0, "vocals"), change("tempo", 1.05))

    result = describe(report, answers(C1="The vocals were made 9 dB louder.", C2="The song was sped up by 5 %."))

    assert result["text"] == "The vocals were made 3.0 dB louder. The song was sped up by 5 %."
    assert [s["written_by"] for s in result["sentences"]] == ["template", "language model"]
    assert [s["source"] for s in result["sentences"]] == ["changes[0]", "changes[1]"]
    assert result["rejected"][0]["text"] == "The vocals were made 9 dB louder."


@pytest.mark.parametrize("broken", ["not json", '{"C1": 1}', "[]"])
def test_a_broken_answer_still_gives_a_text(broken: str) -> None:
    result = describe(VOCALS, lambda messages, schema: Answer(broken, 0, 0, 0))

    assert result["text"] == "The vocals were made 3.3 dB louder."
    assert result["error"]


def test_without_changes_no_model_is_asked() -> None:
    def never(messages: list, schema: dict) -> Answer:
        raise AssertionError("asked")

    assert describe(report_with(), never)["text"] == NOTHING


def test_the_model_has_to_write_one_sentence_for_every_fact() -> None:
    schema = schema_for(facts_of(EVERYTHING))

    assert schema["required"] == list(schema["properties"]) == [f.id for f in facts_of(EVERYTHING)]


class FakeResponse:
    def __init__(self, body: dict) -> None:
        self.body = body

    def json(self) -> dict:
        return self.body


def test_ollama_answers_with_text_tokens_and_time(monkeypatch: pytest.MonkeyPatch) -> None:
    sent = {}

    def post(url: str, json: dict, timeout: float) -> FakeResponse:
        sent.update(json, url=url)
        return FakeResponse({"message": {"content": "{}"}, "done_reason": "stop", "prompt_eval_count": 7, "eval_count": 3,
                             "total_duration": 2_000_000_000})

    monkeypatch.setattr(requests, "post", post)

    assert ask(SETTINGS, [], {"type": "object"}) == Answer("{}", 7, 3, 2.0)
    assert sent["url"] == "http://test/api/chat" and sent["format"] == {"type": "object"} and "think" not in sent


@pytest.mark.parametrize("body", [{"error": "model not found"}, {"message": {"content": "{"}, "done_reason": "length"}])
def test_a_failed_or_cut_answer_is_an_error(monkeypatch: pytest.MonkeyPatch, body: dict) -> None:
    monkeypatch.setattr(requests, "post", lambda *a, **k: FakeResponse(body))

    with pytest.raises(LanguageModelError):
        ask(SETTINGS, [], {})


def test_a_stopped_server_is_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*a: object, **k: object) -> None:
        raise requests.ConnectionError("refused")

    monkeypatch.setattr(requests, "post", refuse)

    with pytest.raises(LanguageModelError, match="http://test"):
        ask(SETTINGS, [], {})


def test_llm_settings_come_from_the_environment() -> None:
    assert load_llm_settings({}) == LlmSettings("http://127.0.0.1:11434", "qwen3.5:4b", 120)
    assert load_llm_settings({"LLM_URL": "http://ollama:11434/", "LLM_MODEL": "x", "LLM_TIMEOUT_SEC": "9"}) == \
        LlmSettings("http://ollama:11434", "x", 9)
    with pytest.raises(ValueError, match="LLM_TIMEOUT_SEC"):
        load_llm_settings({"LLM_TIMEOUT_SEC": "soon"})


def test_a_change_without_a_name_is_admitted() -> None:
    assert describe(report_with() | {"unnamed_change": True})["text"] == UNNAMED
    assert describe(report_with() | {"unnamed_change": False})["text"] == NOTHING


def test_a_small_measured_change_is_said_without_probably() -> None:
    """Its confidence is that of the rule that did not name it."""
    slower = change("tempo", 0.995, confidence=0.03) | {"measured": True}

    assert describe(report_with(slower))["text"] == "The tempo was made 0.5 % slower."
