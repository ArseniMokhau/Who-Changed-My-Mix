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
from facts import Fact, facts_of
from language_model import Answer, LanguageModelError, UnusableAnswerError, ask, load_llm_settings

SCHEMA = "wcmm-text-1"
NOTHING = "No changes were found. This does not prove that the two files are the same."
RULES = """You put facts about two versions of a song into words, for a musician.

You get a list of facts. For every fact write one short, complete sentence in the past tense that can be
understood on its own.

- Say everything the fact says: what was changed, on what, how much, and where.
- Copy numbers in digits and units exactly (3.0 dB). Do not calculate.
- Some facts are not certain. Their sentences need the word "probably" too.
- Add nothing: no reasons, no opinions, no effects, nothing about what stayed the same."""
# small models weigh the end of a prompt most, so the rules they forget are repeated there
REMINDER = "Write one sentence for each fact. Name what was changed and how, and repeat its numbers in digits."
Ask = Callable[[list[dict[str, str]], dict], Answer]


def _for_model(fact: Fact) -> dict[str, object]:
    """A fact in words a small model understands: a direction is part of the amount, not a sign."""
    up = fact.direction > 0
    louder, boosted = "louder" if up else "quieter", "boosted" if up else "reduced"
    change = {"gain": "volume", "stem_gain": "volume", "loudness": "loudness of the whole mix went " + ("up" if up else "down"),
              "tempo": "tempo", "pitch": "pitch", "eq": "tone, with an equaliser", "stem_eq": "tone, with an equaliser", "reverb": "reverb was added",
              "stem_reverb": "reverb was added", "compression": "was compressed", "stem_added": "was added",
              "stem_removed": "was removed", "part_replaced": "a part was replaced with something else",
              "cut": "a part was added" if up else "a part was cut out"}[fact.type]
    names = {"cut": ("length", "at"), "part_replaced": ("from", "to"), "loudness": ("before", "after"),
             "eq": ("amount", "around"), "stem_eq": ("amount", "around")}.get(fact.type, ("amount",))
    after = {"gain": louder, "stem_gain": louder, "eq": boosted, "stem_eq": boosted, "tempo": "faster" if up else "slower",
             "pitch": "higher" if up else "lower"}.get(fact.type)
    out: dict[str, object] = {}
    if fact.type not in ("cut", "part_replaced", "tempo", "pitch", "loudness"):
        out["on"] = {None: "the whole mix", "other": "the other instruments"}.get(fact.stem, f"the {fact.stem}")
    out["change"] = change if fact.certain else f"probably {change}"
    out |= {name: str(number) for name, number in zip(names, fact.numbers, strict=False)}
    if after and "amount" in out:
        out["amount"] = f"{out['amount']} {after}"
    return out


def messages_for(facts: list[Fact]) -> list[dict[str, str]]:
    listed = json.dumps({f.id: _for_model(f) for f in facts}, indent=1)
    unsure = ", ".join(f.id for f in facts if not f.certain)
    reminder = f'{REMINDER} Use the word "probably" for: {unsure}.' if unsure else REMINDER
    return [{"role": "system", "content": RULES}, {"role": "user", "content": f"{listed}\n\n{reminder}"}]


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
        sentences.append({"text": written[fact.id].text if by_model else fact.plain, "source": fact.source,
                          "confidence": fact.confidence, "written_by": "language model" if by_model else "template"})
    return {"schema": SCHEMA, "text": " ".join(s["text"] for s in sentences) or NOTHING, "sentences": sentences,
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
