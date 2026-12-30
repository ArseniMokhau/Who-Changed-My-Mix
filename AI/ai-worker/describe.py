"""Describes a report of report.py in a few sentences.

Usage:  python describe.py report.json [--no-llm]

A local language model words the facts, check_text.py checks every sentence, and a sentence that fails is replaced
by the fixed one of facts.py. Without a language model the whole text consists of fixed sentences."""

import argparse
import json
from collections.abc import Callable
from functools import partial
from pathlib import Path

from check_text import Sentence, problems
from facts import Fact, clock, facts_of
from language_model import Answer, LanguageModelError, UnusableAnswerError, ask, load_llm_settings

SCHEMA = "wcmm-text-1"
NOTHING = "No changes were found. This does not prove that the two files are the same."
# No examples in the rules: a small model repeats them. An example "3.0 dB" came back as an invented amount.
RULES = """You put facts about two versions of a song into words, for a musician.

You get a list of facts. For every fact write one short, complete sentence in the past tense that can be
understood on its own.

- Say everything the fact says: what was changed, on what, how much, and where.
- Copy numbers and units exactly, in digits. Do not calculate. If a fact has no number, write none.
- Add nothing: no reasons, no opinions, no effects, nothing about what stayed the same."""
# Small models weigh the end of a prompt most, so the rules they forget are repeated there
REMINDER = "Write one sentence for each fact. Name what was changed and how, and repeat its numbers in digits."
TOO_DIFFERENT = "The two files have too little in common to compare them. They may be different songs."
UNNAMED = "Something was changed, but the program cannot say what."
Ask = Callable[[list[dict[str, str]], dict], Answer]


def _for_model(fact: Fact) -> dict[str, object]:
    """A fact in words a small model understands: a direction is part of the amount, not a sign."""
    up = fact.direction > 0
    on = {None: "the whole mix", "other": "the other instruments"}.get(fact.stem, f"the {fact.stem}")
    whole = {"stem_added": f"{on} joined the song (added)", "stem_removed": f"{on} left the song (removed)",
             "part_replaced": "a part of the song was replaced with something else",
             "loudness": f"the loudness {'rose' if up else 'fell'}"}
    # "the tone of the vocals", because from "tone" and "vocals" the model made "the tone on the vocals"
    changed = {"gain": f"the volume of {on}", "tempo": f"the tempo of {on}", "pitch": f"the pitch of {on}", "eq": f"the tone of {on}"}
    applied = {"reverb": "reverb was added", "compression": "compressed"}
    names = {"part_replaced": ("start", "end"), "loudness": ("from", "to"),
             "eq": ("amount", "around"), "stem_eq": ("amount", "around")}.get(fact.type, ("amount",))
    after = {"gain": "louder" if up else "quieter", "eq": "boosted" if up else "reduced", "tempo": "faster" if up else "slower",
             "pitch": "higher" if up else "lower"}.get(fact.type.removeprefix("stem_"))
    kind = fact.type.removeprefix("stem_")
    if fact.type == "cut":
        length = f" of {fact.numbers[0]}" if fact.numbers else ""
        what = f"a part{length} was {'added' if up else 'cut out'}"
        return {"what": what} | ({"at": clock(fact.numbers[1].value)} if fact.numbers else {})
    out: dict[str, object] = {"what": applied[kind], "on": on} if kind in applied else {"what": whole.get(fact.type) or changed[kind]}
    if kind == "eq":
        out["with"] = "an equaliser"
    out |= {name: str(number) for name, number in zip(names, fact.numbers, strict=False)}
    if after and "amount" in out:
        out["amount"] = f"{out['amount']} {after}"
    return out


def messages_for(facts: list[Fact]) -> list[dict[str, str]]:
    listed = json.dumps({f.id: _for_model(f) for f in facts}, indent=1)
    return [{"role": "system", "content": RULES}, {"role": "user", "content": f"{listed}\n\n{REMINDER}"}]


def schema_for(facts: list[Fact]) -> dict:
    """One sentence for every fact, under its id. So no fact is forgotten and none is invented."""
    ids = [f.id for f in facts]
    return {"type": "object", "properties": {i: {"type": "string"} for i in ids}, "required": ids, "additionalProperties": False}


def read_sentences(answer: str) -> list[Sentence]:
    try:
        return [Sentence(text.strip(), source) for source, text in json.loads(answer).items()]
    except (ValueError, AttributeError) as error:
        raise UnusableAnswerError(f"The answer is not in the asked form: {error}") from error


def describe(report: dict, ask_model: Ask | None = None) -> dict:
    facts = facts_of(report)
    written: dict[str, Sentence] = {}
    error = None
    if facts and ask_model:
        try:
            written = {s.source: s for s in read_sentences(ask_model(messages_for(facts), schema_for(facts)).text)}
        except LanguageModelError as problem:
            error = str(problem)
    wrong = {s.source: found for s in written.values() if (found := problems(s, facts))}
    sentences = []
    for fact in facts:
        by_model = fact.id in written and fact.id not in wrong
        sentences.append({"text": fact.as_sure(written[fact.id].text if by_model else fact.sentence), "source": fact.source,
                          "confidence": fact.confidence, "written_by": "language model" if by_model else "template"})
    empty = TOO_DIFFERENT if not report.get("comparable", True) else UNNAMED if report.get("unnamed_change") else NOTHING
    return {"schema": SCHEMA, "text": " ".join(s["text"] for s in sentences) or empty, "sentences": sentences,
            "rejected": [{"text": written[i].text, "problems": found} for i, found in wrong.items()], "error": error}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("report", type=Path)
    ap.add_argument("--no-llm", action="store_true")
    a = ap.parse_args()
    model = None if a.no_llm else partial(ask, load_llm_settings())
    print(json.dumps(describe(json.loads(a.report.read_text(encoding="utf-8")), model), indent=2))


if __name__ == "__main__":
    main()
