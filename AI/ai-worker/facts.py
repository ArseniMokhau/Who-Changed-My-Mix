"""Turns the JSON of report.py into single facts, each with an id and the place in the JSON it comes from.

A language model gets these facts and nothing else, and check_text.py compares its sentences with them. Every
fact can also say itself in one fixed sentence, which needs no language model at all."""

import re
from dataclasses import dataclass

from classify import STEM_TYPES

CERTAIN = 0.9  # below this a sentence says "probably"
MIN_LOUDNESS_LU = 0.5


@dataclass(frozen=True)
class Number:
    value: float
    unit: str  # dB, %, s, Hz, LUFS or semitones

    def __str__(self) -> str:
        shown = f"{abs(self.value):.0f}" if self.unit == "Hz" else f"{abs(self.value):.1f}"
        return f"{'-' if self.unit == 'LUFS' and self.value < 0 else ''}{shown} {self.unit}"


@dataclass(frozen=True)
class Fact:
    id: str
    source: str  # where in the report it stands
    type: str
    sentence: str
    confidence: float = 1.0
    stem: str | None = None
    numbers: tuple[Number, ...] = ()  # the first one is the amount, if there is one
    direction: int = 0  # 1: louder, faster, higher, longer; -1: the opposite

    @property
    def certain(self) -> bool:
        return self.confidence >= CERTAIN

    def as_sure(self, sentence: str) -> str:
        """The sentence, with "probably" where the report is not sure."""
        return sentence if self.certain else f"Probably {sentence[0].lower()}{sentence[1:]}"


def clock(seconds: float) -> str:
    """A place in the song as the dashboard shows it: 72.4 s is 1:12."""
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def _sign(value: float) -> int:
    return (value > 0) - (value < 0)


def _confidence(change: dict) -> float:
    """A measured change has no "probably": the confidence is that of the rule that did not name it."""
    return 1.0 if change.get("measured") else change["confidence"]


def _region_facts(change: dict, i: int, report: dict) -> list[Fact]:
    """Cuts and replaced parts: one fact for each place."""
    common = {"type": change["type"], "confidence": _confidence(change)}
    out = []
    if change["type"] == "cut":
        for n, cut in enumerate(report["regions"]["cuts"]):
            length, at = Number(abs(round(cut["missing"], 1)), "s"), Number(round(cut["at"], 1), "s")
            text = f"A part of {length} was {'cut out' if cut['missing'] > 0 else 'added'} at {clock(at.value)}."
            out.append(Fact(f"C{i + 1}.{n + 1}", f"regions.cuts[{n}]", sentence=text,
                            numbers=(length, at), direction=-_sign(cut["missing"]), **common))
    else:
        for n, part in enumerate(report["regions"]["different"]):
            start, end = Number(round(part["start"], 1), "s"), Number(round(part["end"], 1), "s")
            out.append(Fact(f"C{i + 1}.{n + 1}", f"regions.different[{n}]", numbers=(start, end),
                            sentence=f"The part from {start} to {end} was replaced with something else.", **common))
    return out


def _change_fact(change: dict, i: int) -> Fact:
    kind, amount, stem = change["type"], change["amount"], change["stem"]
    who = f"The {'other instruments' if stem == 'other' else stem}" if stem else \
        "One of the stems" if kind in STEM_TYPES else "The whole mix"
    were = "were" if stem in ("drums", "vocals", "other") else "was"
    numbers: tuple[Number, ...] = ()
    direction = 0
    if kind in ("gain", "stem_gain", "eq", "stem_eq", "pitch", "tempo") and amount is not None:
        value = round(100 * (amount - 1), 1) if kind == "tempo" else round(amount, 1)
        numbers = (Number(value, {"tempo": "%", "pitch": "semitones"}.get(kind, "dB")),)
        direction = _sign(value)
    if frequency := re.search(r"(\d+) Hz", change["detail"] or ""):
        numbers += (Number(float(frequency[1]), "Hz"),)
    by = numbers[0] if numbers else None
    if kind in ("eq", "stem_eq"):
        where = f", most of all around {numbers[1]} ({'+' if direction > 0 else '-'}{by})" if len(numbers) > 1 else ""
        sentence = f"{who} {were} changed with an equaliser{where}."
    elif kind in ("gain", "stem_gain"):
        sentence = f"{who} {were} made {by} {'louder' if direction > 0 else 'quieter'}." if by else f"{who} changed in volume."
    elif kind == "tempo":
        sentence = f"The tempo was made {by} {'faster' if direction > 0 else 'slower'}."
    elif kind == "pitch":
        sentence = f"The pitch was moved {by} {'higher' if direction > 0 else 'lower'}."
    else:
        verb = {"stem_added": "added", "stem_removed": "removed", "compression": "compressed",
                "cut": "cut", "part_replaced": "partly replaced"}.get(kind)
        sentence = f"{who} {were} {verb}." if verb else f"Reverb was added to {who[0].lower()}{who[1:]}."
        direction = {"stem_reverb": 1, "reverb": 1, "compression": -1}.get(kind, 0)
    return Fact(f"C{i + 1}", f"changes[{i}]", kind, sentence, _confidence(change), stem, numbers, direction)


def facts_of(report: dict) -> list[Fact]:
    """The changes, the surest first, and the loudness when it differs clearly."""
    out: list[Fact] = []
    for i, change in enumerate(report["changes"]):
        out += (_region_facts(change, i, report) if change["type"] in ("cut", "part_replaced") else []) or [_change_fact(change, i)]
    loudness = report["metrics"]["loudness"]
    before, after = (Number(loudness[v]["lufs"], "LUFS") for v in ("original", "suspect"))
    if out and abs(after.value - before.value) >= MIN_LOUDNESS_LU:
        out.append(Fact("M1", "metrics.loudness", "loudness", f"The loudness went from {before} to {after}.",
                        numbers=(before, after), direction=_sign(after.value - before.value)))
    return out
