"""Checks a text about two versions against the facts it was written from.

Every sentence belongs to one fact. It passes only if its numbers, units, direction, stem and type of change are
those of the fact, if it leaves none of them out, and if it adds no doubt, opinion, reason or denial. (Whether a
change is only probable is not left to the writer: describe.py adds that word itself.) The check knows English words only and is strict: when in doubt, a sentence fails."""

import re
from dataclasses import dataclass, replace

from facts import Fact, clock

NUMBER = re.compile(r"(?<![\w.])([-+−]?)(\d+(?:[.,]\d+)?)\s*(dB|%|percent|LUFS|LU|kHz|Hz|semitones?|seconds?|secs?|s\b)?", re.IGNORECASE)
CLOCK = re.compile(r"(?<![\w.:])\d+:\d\d(?:\.\d+)?")  # a place in the song, such as 1:12
UNITS = {"db": "dB", "%": "%", "percent": "%", "lufs": "LUFS", "lu": "LU", "khz": "Hz", "hz": "Hz", "s": "s"}
NUMBER_WORDS = r"two|three|four|five|six|seven|eight|nine|ten|half|twice|double[ds]?"
ROUNDED = 0.1  # "3 dB" may stand for 3.3 dB, but "1 dB" not for 0.6 dB

UP = r"louder|higher|faster|sped up|rais(?:ed?|ing)|increas\w*|boost\w*|longer|upwards?|up by|gained"
DOWN = r"quieter|softer|lower\w*|slower|reduc\w*|decreas\w*|shorter|downwards?|down by|slowed|attenuat\w*|dropped"
HEDGE = r"probably|likely|may|might|possibly|appears?|seems?|perhaps|apparently"
# words that only fit certain types of change
TYPE_WORDS = {
    r"reverb\w*": {"reverb", "stem_reverb"},
    r"eq|equali[sz]\w*|treble|tone|tonal|frequenc\w*": {"eq", "stem_eq"},
    r"compress\w*|dynamics?|dynamic range": {"compression"},
    r"tempo|speed\w*|sped|faster|slower|slowed": {"tempo"},
    r"pitch\w*|semitones?|transpos\w*|musical key": {"pitch"},
    r"replac\w*|swapp\w*|substitut\w*": {"part_replaced"},
    r"cut|shorter|shorten\w*|trimm\w*|longer|length\w*|duration|extend\w*|timing": {"cut"},
    r"shift\w*": {"pitch"},
    r"add(?:ed|ing|ition)?|introduced|inserted": {"stem_added", "reverb", "stem_reverb", "cut"},
    r"remov\w*|delet\w*|missing|taken out": {"stem_removed", "cut"},
    r"loud\w*|quiet\w*|volume|level\w*|gain\w*|softer": {"gain", "stem_gain", "loudness"},
}
# at least one of these has to be there for the sentence to have said the change
NAMES = {
    "reverb": r"reverb\w*", "eq": r"eq|equali[sz]\w*|treble|tone|tonal|frequenc\w*", "compression": r"compress\w*",
    "tempo": r"tempo|speed\w*|sped|faster|slower|slowed", "pitch": r"pitch\w*|semitones?|transpos\w*", "part_replaced": r"replac\w*|swapp\w*",
    "cut": r"cut|remov\w*|shorter|add(?:ed)?|inserted|longer|repeat\w*", "stem_added": r"added|introduced|joined",
    "stem_removed": r"removed|taken out|deleted|left", "gain": r"loud\w*|quiet\w*|volume|level|gain|softer", "loudness": r"loud\w*|LUFS",
}
STEMS = {"drums": r"drums?|percussion", "bass": r"bass", "vocals": r"vocals?|voices?|sing(?:er|ing)", "other": r"other\w*"}
UNKNOWN = (r"guitars?|pianos?|synth\w*|keyboards?|strings|brass|choir|stereo|pann\w*|limit(?:er|ing)|distort\w*|nois\w*|delay\w*|"
           r"echo\w*|auto-?tun\w*|fad(?:e|ed|ing)|normali[sz]\w*|verse|chorus|intro|outro|bridge|mp3|clipp\w*")
OPINION = (r"improv\w*|better|worse|enhanc\w*|profession\w*|inten[dt]\w*|in order to|because|so that|to make|giving|creat\w*|"
           r"result\w*|bright\w*|dark\w*|warm\w*|punch\w*|clean\w*|clear\w*|rich\w*|power\w*|energ\w*|feel\w*|impact\w*|"
           r"significant\w*|slight\w*|subtl\w*|dramatic\w*|noticeabl\w*|suggest\w*|emphasi\w*|focus\w*|overall|engineers?|producers?|artists?")
# "something was added to the vocals" is not "the vocals were added"
PART_OF_STEM = r"something|effects?|elements?|sounds?|extra|more|addition\w*|(?:to|from) the (?:drums?|bass|vocals?|other)|had|parts?"
DENIAL = r"no|not|never|nothing|none|without|unchanged|unaltered|same|neither|nor|remain\w*|\w+n't"
# "cut out by 4.9 s" can mean the length of the cut or how much a part was shortened: two readers could not tell
UNCLEAR_CUT = r"\bby\s+(?:about\s+|around\s+)?\d"
SIGNED = ("gain", "stem_gain", "tempo", "pitch")  # a change of these without a direction says too little


@dataclass(frozen=True)
class Sentence:
    text: str
    source: str  # id of its fact


def _has(words: str, text: str) -> list[str]:
    return [m[0] for m in re.finditer(rf"\b(?:{words})\b", text, re.IGNORECASE)]


def _fits(number: re.Match[str], fact: Fact) -> bool:
    """Does the fact have this number, rounded as in the text and with the same unit?"""
    sign, digits, unit = number[1].replace("−", "-"), number[2].replace(",", "."), (number[3] or "").lower()
    scale = 1000 if unit == "khz" else 1
    said, step = float(digits) * scale, scale * 10.0 ** -len(digits.partition(".")[2])
    known = UNITS.get(unit, "s" if unit.startswith("sec") else "semitones" if unit else None)
    for n in fact.numbers:
        off = abs(said - abs(n.value))
        near = off <= 0.5 * step + 1e-9 and off <= ROUNDED * abs(n.value) + 1e-9
        if near and known in (None, n.unit) and (not sign or (sign == "+") == (n.value > 0)):
            return True
    return False


def _is_place(said: str, fact: Fact) -> bool:
    return fact.type == "cut" and len(fact.numbers) > 1 and said == clock(fact.numbers[1].value)


def _missing(text: str, fact: Fact) -> list[str]:
    """What the sentence leaves out: what was changed, on which stem, how much and in which direction."""
    out = []
    if not _has(NAMES[fact.type if fact.type in NAMES else fact.type.removeprefix("stem_")], text):
        out.append(f"does not say the change ({fact.type})")
    if fact.stem and not _has(STEMS[fact.stem], text):
        out.append(f"does not name the stem ({fact.stem})")
    said = [n for n in fact.numbers if any(_fits(m, replace(fact, numbers=(n,))) for m in NUMBER.finditer(CLOCK.sub("", text)))]
    if fact.type == "cut" and fact.numbers:
        length, at = fact.numbers
        out += [] if length in said else ["does not say how long the cut is"]
        out += [] if at in said or CLOCK.search(text) else ["does not say where the cut is"]
    elif fact.numbers and not said:
        out.append("does not say how much or where")
    if fact.type in SIGNED and fact.direction and not _has(f"{UP}|{DOWN}", text) and not re.search(r"(?<!\d)[-+−]\d", text):
        out.append("does not say in which direction")
    return out


def problems(sentence: Sentence, facts: list[Fact]) -> list[str]:
    """Everything that is wrong with the sentence. Empty: every claim is supported."""
    text = sentence.text
    fact = next((f for f in facts if f.id == sentence.source), None)
    if fact is None:
        return ["belongs to no fact"]
    kinds = {fact.type} | ({fact.type.removeprefix("stem_")} if fact.type not in ("stem_added", "stem_removed") else set())

    out = [f"the number {m[0].strip()} is not in its fact" for m in NUMBER.finditer(CLOCK.sub("", text)) if not _fits(m, fact)]
    out += [f"the place {said} is not in its fact" for said in CLOCK.findall(text) if not _is_place(said, fact)]
    if fact.type == "cut" and _has("cut", text) and re.search(UNCLEAR_CUT, text, re.IGNORECASE):
        out.append("does not say clearly that the seconds are the length of the cut")
    if fact.type == "loudness" and re.search(r"\bby\s+[-+−]?\d", text):
        out.append("gives a level as if it were the change")
    out += [f"the number '{w}' is not in its fact" for w in _has(NUMBER_WORDS, text)]
    for words, allowed in TYPE_WORDS.items():
        if (said := _has(words, text)) and not allowed & kinds:
            out.append(f"'{said[0]}' is not in its fact")
    for stem, words in STEMS.items():
        # "other" is also an everyday word, and "bass" also a range of an equaliser
        if stem not in ("other", fact.stem) and not (stem == "bass" and "eq" in kinds) and (said := _has(words, text)):
            out.append(f"'{said[0]}' is not in its fact")
    for words, sign in ((UP, 1), (DOWN, -1)):
        if fact.direction != sign and (said := _has(words, text)):
            out.append(f"'{said[0]}' is the wrong direction")
    out += [f"'{w}' cannot come from the report" for w in _has(UNKNOWN, text)]
    out += [f"'{w}' adds a doubt" for w in _has(HEDGE, text)]
    if fact.type in ("stem_added", "stem_removed"):
        out += [f"'{w}' is not the stem itself" for w in _has(PART_OF_STEM, text)]
    if fact.type == "part_replaced" and _has(r"(?:different|other|another) (?:\w+ )?(?:part|section|element)\w* of|musical|from another", text):
        out.append("says where the new part comes from")
    out += [f"'{w}' is an opinion or a guess" for w in _has(OPINION, text)]
    out += [f"'{w}' denies something" for w in _has(DENIAL, text)]
    return out + _missing(text, fact)
