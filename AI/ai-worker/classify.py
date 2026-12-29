"""Names the changes between two versions and says how sure it is.

Every type of change has its own yes/no rule: a weighted sum of clues, turned into a probability (logistic
regression). The weights are fitted on version histories with known changes by experiments/compare_histories.py
and stored in change_rules.json, where they can be read. When several things were changed at once, the clues look
different, so there is a second set, learned from such pairs too. It is in several_rules.json, fitted by
experiments/choose_rules.py, with one more yes/no rule that picks the set. A change to all stems alike is mastering, a change to
one stem is mixing, and cuts, replaced parts, tempo and pitch are edits.

The rules learned from clear changes and stay silent about small ones. Tempo, pitch and cuts are measured so exactly
that a value above a fixed limit is reported too, marked as measured."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np

from compare import Comparison
from measures import ABSENT_DB, SEMITONES, Change

RULES = Path(__file__).parent / "change_rules.json"
SEVERAL_RULES = RULES.with_name("several_rules.json")
SCOPES = {"cut": "edit", "part_replaced": "edit", "tempo": "edit", "pitch": "edit", "stem_added": "mix",
          "stem_removed": "mix", "stem_gain": "mix", "stem_eq": "mix", "stem_reverb": "mix", "gain": "master",
          "eq": "master", "compression": "master", "reverb": "master"}
STEM_TYPES = tuple(t for t in SCOPES if t.startswith("stem_"))
SONG_TYPES = tuple(t for t in SCOPES if t not in STEM_TYPES)
PRESENT_DB = -25.0  # a stem this far below the mix counts as silent; separation always leaves a little
SURE = 0.5
LARGEST = ("gain", "own_tone", "eq", "fill", "unexplained")  # clues whose largest value over the stems counts
OPPOSITE = {"stem_added": "stem_removed", "stem_removed": "stem_added"}
# %, semitones and seconds. A copy without the change measured less in every pair of the tuning songs; see EXPERIMENTS.md
MEASURED_LIMITS = {"tempo": 0.3, "pitch": 0.15, "cut": 0.3}
Clues = dict[str, float]


@dataclass(frozen=True)
class StemChange:
    before_db: float  # level against the mix in the original
    after_db: float  # and in the suspect
    change: Change

    @property
    def present(self) -> bool:
        return min(self.before_db, self.after_db) > PRESENT_DB


@dataclass(frozen=True)
class Found:
    type: str
    scope: str
    confidence: float  # of the learned rule, so it is low when `measured` is true
    stem: str | None = None
    amount: float | None = None  # tempo ratio, semitones, dB, or seconds for cuts and replaced parts
    detail: str | None = None
    measured: bool = False  # no rule named it, but its value lies above the limit


def share_db(part: float, whole: float) -> float:
    return max(part - whole, ABSENT_DB)


def _log(value: float) -> float:
    """Small differences count when everything else is still."""
    return float(np.log2(max(value, 0.0) + 0.05))


def _logs(clues: Clues, names: tuple[str, ...]) -> Clues:
    return {**clues, **{f"log_{n}": _log(clues[n]) for n in names}}


def _own_tone(stem: Change, mix: Change) -> float:
    """How much the tone curve of a stem differs from that of the whole mix."""
    return float(np.sqrt(np.average((stem.tone_db - mix.tone_db) ** 2, weights=stem.weight)))


def _middle(stems: list[Change], name: str) -> float:
    return float(np.median([getattr(s, name) for s in stems]))


def song_clues(comparison: Comparison, mix: Change, stems: dict[str, StemChange]) -> Clues:
    """Clues for the changes that concern the whole song. Without stems, the mix stands in for them."""
    parts = [s.change for s in stems.values() if s.present] or [mix]
    gains = [p.gain_db for p in parts]
    clues = {
        "tempo": 100 * abs(float(np.log(comparison.tempo_ratio))),
        "pitch": abs(comparison.pitch_semitones),
        "cut": max((abs(c.missing) for c in comparison.cuts), default=0.0),
        "replaced": max((b - a for a, b in comparison.different), default=0.0),
        "gain": abs(mix.gain_db),
        "stems_gain": abs(_middle(parts, "gain_db")),
        "shared_gain": min(abs(g) for g in gains) if min(gains) * max(gains) > 0 else 0.0,
        "gain_spread": max(gains) - min(gains),
        "eq": mix.eq_db,
        "stems_eq": _middle(parts, "eq_db"),
        "own_tone": max(_own_tone(p, mix) for p in parts),
        "unexplained": mix.unexplained_db,
        "squeeze": -mix.squeeze,
        "squeeze_fit": -mix.squeeze_fit,
        "stems_squeeze": -_middle(parts, "squeeze"),
        "stems_squeeze_fit": -_middle(parts, "squeeze_fit"),
        "fill": mix.fill_db,
        "stems_fill": _middle(parts, "fill_db"),
        "least_fill": min(p.fill_db for p in parts),
        "stem_came_or_went": max((abs(s.after_db - s.before_db) for s in stems.values() if not s.present), default=0.0),
    }
    return _logs(clues, ("tempo", "pitch", "cut", "replaced", "gain", "stems_gain", "gain_spread", "eq", "stems_eq",
                         "own_tone", "unexplained", "squeeze", "stems_squeeze", "fill", "stems_fill", "least_fill"))


def stem_clues(name: str, comparison: Comparison, mix: Change, stems: dict[str, StemChange]) -> Clues:
    """Clues for a change to this stem alone: how it differs from the middle and from the strongest other stem."""
    stem, me = stems[name], stems[name].change
    others = [s.change for n, s in stems.items() if n != name and s.present]
    clues = {
        "before": stem.before_db,
        "after": stem.after_db,
        "came": max(0.0, stem.after_db - stem.before_db) if stem.before_db < PRESENT_DB + 8 else 0.0,
        "went": max(0.0, stem.before_db - stem.after_db) if stem.after_db < PRESENT_DB + 8 else 0.0,
        "tempo_or_pitch": min(100 * abs(float(np.log(comparison.tempo_ratio))), 5) + 2 * min(abs(comparison.pitch_semitones), 2),
        "stem_came_or_went": max((abs(s.after_db - s.before_db) for s in stems.values() if not s.present), default=0.0),
        "others_unexplained": _middle(others or [mix], "unexplained_db"),
    }
    here = stem.present and bool(others)
    compared = dict.fromkeys(("gain", "level", "own_tone", "eq", "fill", "unexplained", "eq_above", "fill_above",
                              "unexplained_above", "gain_lead", "tone_lead", "eq_lead", "fill_lead", "unexplained_lead",
                              "tone_to_noise", "gain_to_noise", "fill_to_noise", "gain_to_tone"), 0.0)
    if here:
        usual_gain = _middle(others, "gain_db")
        gain, tone = abs(me.gain_db - usual_gain), _own_tone(me, mix)

        def lead(mine: float, theirs: list[float]) -> float:
            return _log(mine) - _log(max(theirs))

        compared = {
            "gain": gain, "level": abs(me.level_db - _middle(others, "level_db")), "own_tone": tone,
            "eq": me.eq_db, "fill": me.fill_db, "unexplained": me.unexplained_db,
            "eq_above": me.eq_db - _middle(others, "eq_db"), "fill_above": me.fill_db - _middle(others, "fill_db"),
            "unexplained_above": me.unexplained_db - _middle(others, "unexplained_db"),
            "gain_lead": lead(gain, [abs(o.gain_db - usual_gain) for o in others]),
            "tone_lead": lead(tone, [_own_tone(o, mix) for o in others]),
            "eq_lead": lead(me.eq_db, [o.eq_db for o in others]),
            "fill_lead": lead(me.fill_db, [o.fill_db for o in others]),
            "unexplained_lead": lead(me.unexplained_db, [o.unexplained_db for o in others]),
            "tone_to_noise": _log(tone) - _log(me.unexplained_db), "gain_to_noise": _log(gain) - _log(me.unexplained_db),
            "fill_to_noise": _log(me.fill_db) - _log(me.unexplained_db), "gain_to_tone": _log(gain) - _log(tone),
        }
    return _logs({**clues, **compared, "compared": float(here)},
                 ("gain", "level", "own_tone", "eq", "fill", "unexplained", "others_unexplained", "tempo_or_pitch"))


def difference_clues(song: Clues, stems: dict[str, Clues]) -> Clues:
    """How different two versions are as a whole, whatever the change is."""
    largest = {f"largest_{name}": max(abs(s[name]) for s in stems.values()) for name in LARGEST} if stems else {}
    return {name: value for name, value in song.items() if not name.startswith("log_")} | largest


@cache
def load_rules(path: Path = RULES) -> dict[str, dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def probability(rule: dict, clues: Clues) -> float:
    """`rule` has a start value and a weight per clue."""
    total = rule["start"] + sum(weight * clues[name] for name, weight in rule["weights"].items())
    return float(1 / (1 + np.exp(-np.clip(total, -30, 30))))


def rules_for(song: Clues, stems: dict[str, Clues]) -> dict[str, dict]:
    """The rules that fit these versions: one step apart or several. The second set needs the stems."""
    if not stems:
        return load_rules()["mix_only"]
    several = load_rules(SEVERAL_RULES)
    if probability(several["several_steps"], difference_clues(song, stems)) > SURE:
        return several["with_stems"]
    return load_rules()["with_stems"]


def named_changes(song: Clues, stems: dict[str, Clues], rules: dict[str, dict] | None = None) -> list[tuple[str, str | None, float]]:
    """Type, stem and confidence of every change above one half, the surest first."""
    rules = rules or rules_for(song, stems)
    named = [(kind, None, probability(rules[kind], song)) for kind in (SONG_TYPES if stems else SCOPES)]
    named += [(kind, name, probability(rules[kind], clues)) for name, clues in stems.items() for kind in STEM_TYPES]
    kept: list[tuple[str, str | None, float]] = []
    for kind, stem, p in sorted((n for n in named if n[2] > SURE), key=lambda n: -n[2]):
        if (OPPOSITE.get(kind), stem) not in [k[:2] for k in kept]:  # a stem cannot be added and removed at once
            kept.append((kind, stem, p))
    return kept


def measured_changes(song: Clues, named: list[tuple[str, str | None, float]]) -> list[str]:
    """Types that no rule named although their value is too large for an unchanged copy."""
    known = {kind for kind, _, _ in named}
    return [kind for kind, limit in MEASURED_LIMITS.items() if kind not in known and song[kind] >= limit]


def _tone_detail(change: Change) -> tuple[float, str]:
    """The strongest point of the tone curve among the pitches that carry sound."""
    heard = np.where(change.weight > np.percentile(change.weight, 20), change.tone_db, 0)
    top = int(np.abs(heard).argmax())
    return round(float(heard[top]), 1), f"strongest around {round(float(SEMITONES[top]), -1):.0f} Hz"


def _stem_amount(kind: str, name: str, mix: Change, stems: dict[str, StemChange]) -> tuple[float | None, str | None]:
    change = stems[name].change
    if kind == "stem_gain":
        others = [s.change for n, s in stems.items() if n != name and s.present] or [mix]
        return round(change.gain_db - _middle(others, "gain_db"), 1), None
    return _tone_detail(change) if kind == "stem_eq" else (None, None)


def classify(comparison: Comparison, mix: Change, stems: dict[str, StemChange],
             rules: dict[str, dict] | None = None) -> list[Found]:
    """All changes with a confidence above one half, the surest first, and then those that were only measured.
    Without stems, a change to one of them is only reported as a change to some stem. `rules` has one rule per type
    and is only given in experiments and tests, which want to know what these rules find alone."""
    each = {name: stem_clues(name, comparison, mix, stems) for name in stems}
    usual_gain = _middle([s.change for s in stems.values() if s.present] or [mix], "gain_db")
    amounts: dict[str, tuple[float | None, str | None]] = {
        "tempo": (comparison.tempo_ratio, None), "pitch": (comparison.pitch_semitones, None),
        "cut": (max((c.missing for c in comparison.cuts), key=abs, default=None), None),
        "part_replaced": (round(sum(b - a for a, b in comparison.different), 2), None),
        "gain": (round(usual_gain, 1), None), "eq": _tone_detail(mix),
    }
    song = song_clues(comparison, mix, stems)
    named = named_changes(song, each, rules)
    found = []
    for kind, stem, p in named:
        amount, detail = _stem_amount(kind, stem, mix, stems) if stem else amounts.get(kind, (None, None))
        found.append(Found(kind, SCOPES[kind], round(p, 3), stem=stem, amount=amount, detail=detail))
    if rules is None:
        used = rules_for(song, each)
        found += [Found(kind, SCOPES[kind], round(probability(used[kind], song), 3), amount=amounts[kind][0], measured=True)
                  for kind in measured_changes(song, named)]
    return found
