"""The language model as the only judge: it gets the measured numbers and has to name the changes itself.

In describe.py the model only words what classify.py found. Here nothing is decided before: the answer
(`changes`, `scopes`) is taken out of the report and the model reads the metrics. Ollama enforces a list of known
types, so an answer can be wrong but never unreadable. The prompts were written on the tuning songs."""

import json

from classify import STEM_TYPES
from language_model import LlmSettings, UnusableAnswerError, ask

MAX_CHANGES = 5
STEMS = ("drums", "bass", "other", "vocals")
TYPES = {
    "cut": "a part was cut out; listed under cuts",
    "part_replaced": "a part was replaced with other music; listed under replaced",
    "tempo": "the song is faster or slower",
    "pitch": "the song is higher or lower",
    "gain": "the whole mix is louder or quieter: gain_db of the mix and of all stems moved alike",
    "eq": "an equaliser on the whole mix: eq_db is high for the mix and for all stems",
    "compression": "the whole mix was compressed: squeeze is high for the mix",
    "reverb": "reverb on the whole mix: fill_db is high for the mix and for most stems",
    "stem_added": "a stem is new: its share was far below -25 dB and is now above",
    "stem_removed": "a stem is gone: its share is now far below -25 dB",
    "stem_gain": "one stem is louder or quieter: its gain_db moved and that of the other stems did not",
    "stem_eq": "an equaliser on one stem: its eq_db is high and that of the other stems is not",
    "stem_reverb": "reverb on one stem: its fill_db is high and that of the other stems is not"}
RULES = """You compare two versions of a song. You get numbers that were measured on both files and decide what was changed.

The numbers:
- gain_db: how much louder (+) or quieter (-) it became. eq_db: how much its tone changed. squeeze: how much loud moments were
  turned down. fill_db: how much quiet moments were filled up. share_db: level of a stem against the mix, before and after.

The possible changes:
""" + "\n".join(f"- {name}: {meaning}" for name, meaning in TYPES.items())
# what harmless copies and real changes of the tuning songs look like
LIMITS = """

Small numbers are normal, because the measurement is not exact. Usual limits: tempo from 1 %, pitch from 0.3 semitones,
cuts from 1 s, replaced parts from 2.4 s, gain_db of the mix from 0.6, gain_db of one stem from 1.9, eq_db of the mix from 0.7,
eq_db of one stem from 0.8, squeeze from 0.18, fill_db from 1.5. If a stem was added or removed, or if the tempo or pitch changed,
the other numbers move too and mean nothing."""
REMINDER = "Which changes were made? Most pairs have one change, some have none, few have up to three. Name only what the numbers show."
EXAMPLES = "limits and examples"  # the same rules, and a few solved pairs of tuning songs as earlier questions
PROMPTS = {"meanings": RULES, "meanings and limits": RULES + LIMITS, EXAMPLES: RULES + LIMITS}
SCHEMA = {"type": "object", "required": ["changes"], "properties": {"changes": {"type": "array", "maxItems": MAX_CHANGES, "items": {
    "type": "object", "required": ["type", "stem"],
    "properties": {"type": {"enum": list(TYPES)}, "stem": {"enum": [*STEMS, "none"]}}}}}}


def numbers_of(report: dict) -> str:
    """The metrics without the answer, short and with the units in the names."""
    metrics, regions = report["metrics"], report["regions"]

    def sound(m: dict) -> str:
        return f"gain_db {m['gain_db']:+.1f}, eq_db {m['eq_db']:.1f}, squeeze {max(-m['squeeze'], 0):.2f}, fill_db {m['fill_db']:.1f}"

    lines = [f"tempo: {100 * (metrics['tempo_ratio'] - 1):+.1f} %", f"pitch: {metrics['pitch_semitones'] + 0:+.1f} semitones",
             "cuts: " + ("; ".join(f"{c['missing']:.1f} s at {c['at']:.1f} s" for c in regions["cuts"]) or "none"),
             "replaced: " + ("; ".join(f"{p['start']:.1f} to {p['end']:.1f} s" for p in regions["different"]) or "none"),
             f"mix: {sound(metrics['mix'])}"]
    lines += [f"{name}: share_db {m['share_before_db']:.0f} -> {m['share_after_db']:.0f}, {sound(m)}"
              for name, m in metrics["stems"].items()]
    return "\n".join(lines)


def names_in(answer: str) -> set[str]:
    """The named changes, written like `stem_gain:vocals`. A stem given to a change of the whole mix does not count."""
    try:
        changes = json.loads(answer)["changes"]
        return {c["type"] + (f":{c['stem']}" if c["type"] in STEM_TYPES else "") for c in changes}
    except (ValueError, KeyError, TypeError) as error:
        raise UnusableAnswerError(f"The answer is not in the asked form: {error}") from error


def _question(report: dict) -> dict[str, str]:
    return {"role": "user", "content": f"{numbers_of(report)}\n\n{REMINDER}"}


def messages_for(report: dict, prompt: str, solved: list[dict]) -> list[dict[str, str]]:
    """`solved` are pairs with their true changes; they are shown as questions that were answered before."""
    messages = [{"role": "system", "content": PROMPTS[prompt]}]
    for pair in solved if prompt == EXAMPLES else []:
        answer = {"changes": [{"type": c["type"], "stem": c["stem"] or "none"} for c in pair["true"]]}
        messages += [_question(pair["report"]), {"role": "assistant", "content": json.dumps(answer)}]
    return [*messages, _question(report)]


def name_changes(report: dict, settings: LlmSettings, prompt: str, solved: list[dict]) -> dict:
    messages = messages_for(report, prompt, solved)
    try:
        a = ask(settings, messages, SCHEMA)
        return {"found": sorted(names_in(a.text)), "tokens_in": a.tokens_in, "tokens_out": a.tokens_out, "seconds": a.seconds}
    except UnusableAnswerError as error:
        return {"found": [], "error": str(error)}
