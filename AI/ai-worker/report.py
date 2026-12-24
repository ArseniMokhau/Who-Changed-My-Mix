"""Compares two versions of a song and writes everything it finds as JSON.

Usage:  python report.py original.wav suspect.wav [--no-stems]

compare.py lines both files up, stems.py splits them, measures.py measures every stem, classify.py names the
changes. changed.py then says whether anything was changed at all, also something without a name. When the files share
too few moments, as two different songs do, no change is named and "comparable" is false. With --no-stems
nothing is separated: much faster on a CPU, but a changed stem cannot be named and changed.py is not asked."""

import argparse
import json
from dataclasses import asdict, dataclass

import librosa
import numpy as np

import measures
from alignment import Alignment
from changed import chance_of_change
from classify import SURE, Found, StemChange, classify, share_db
from compare import SR as COMPARE_SR
from compare import Comparison, compare_aligned
from loudness import crest_factor, loudness, loudness_range
from measures import Change, energy, levels, match, measure, usable

SCHEMA = "wcmm-report-1"
MIN_SHARED = 0.1  # part of the suspect that must match some place of the original; see EXPERIMENTS.md


@dataclass(frozen=True)
class Analysis:
    comparison: Comparison
    mix: Change
    stems: dict[str, StemChange]
    shared: float  # part of the suspect that was compared


def load(path: str) -> np.ndarray:
    return librosa.load(path, sr=measures.SR, mono=True)[0]


def tables(y: np.ndarray, with_stems: bool = True) -> dict[str, np.ndarray]:
    """The levels of the mix and of its stems."""
    parts = {"mix": levels(y)}
    if with_stems:
        from stems import separate  # loads a large model, so only when it is needed

        parts |= {name: levels(stem) for name, stem in separate(y).items()}
    return parts


def analyse(original: dict[str, np.ndarray], suspect: dict[str, np.ndarray], comparison: Comparison,
            alignment: Alignment) -> Analysis:
    positions = usable(alignment.positions(len(suspect["mix"])), comparison.different, [c.at for c in comparison.cuts])
    shared = float(np.mean(positions >= 0))
    if shared < MIN_SHARED:  # the numbers mean little now, but they exist
        positions = np.linspace(0, len(original["mix"]) - 1, len(suspect["mix"]))
    pairs = {name: match(original[name], suspect[name], positions, comparison.pitch_semitones) for name in original}
    before, after = (energy(table) for table in pairs["mix"])
    stems = {name: StemChange(share_db(energy(a), before), share_db(energy(b), after), measure(a, b))
             for name, (a, b) in pairs.items() if name != "mix"}
    return Analysis(comparison, measure(*pairs["mix"]), stems, shared)


def _loudness(y: np.ndarray) -> dict[str, float]:
    return {"lufs": round(loudness(y, measures.SR), 1), "range_lu": round(loudness_range(y, measures.SR), 1),
            "crest_db": round(crest_factor(y), 1)}


def _numbers(change: Change) -> dict[str, float]:
    return {"level_db": round(change.level_db, 1), "gain_db": round(change.gain_db, 1), "eq_db": round(change.eq_db, 2),
            "squeeze": round(change.squeeze, 3), "fill_db": round(change.fill_db, 2)}


def scopes(changes: list[Found]) -> dict[str, float]:
    """Edit, mix or master, each as sure as its surest change."""
    out: dict[str, float] = {}
    for change in changes:
        out[change.scope] = max(out.get(change.scope, 0.0), change.confidence)
    return out


def report(original: np.ndarray, suspect: np.ndarray, with_stems: bool = True) -> dict:
    return report_from(original, suspect, tables(original, with_stems), tables(suspect, with_stems))


def report_from(original: np.ndarray, suspect: np.ndarray, before: dict[str, np.ndarray], after: dict[str, np.ndarray]) -> dict:
    """The report, when the levels of both versions are already known."""
    small = [librosa.resample(y, orig_sr=measures.SR, target_sr=COMPARE_SR) for y in (original, suspect)]
    comparison, alignment = compare_aligned(*small)
    found = analyse(before, after, comparison, alignment)
    comparable = found.shared >= MIN_SHARED
    changes = classify(found.comparison, found.mix, found.stems) if comparable else []
    changed = chance_of_change(found.comparison, found.mix, found.stems)
    return {
        "schema": SCHEMA,
        "method": "stems" if len(before) > 1 else "mix_only",
        "comparable": comparable,
        "changes": [asdict(c) for c in changes],
        "scopes": scopes(changes),
        "changed": None if changed is None else round(changed, 3),
        "unnamed_change": comparable and not changes and changed is not None and changed > SURE,
        "regions": {"different": [{"start": a, "end": b} for a, b in comparison.different],
                    "cuts": [asdict(c) for c in comparison.cuts]},
        "metrics": {
            "tempo_ratio": comparison.tempo_ratio, "pitch_semitones": comparison.pitch_semitones,
            "similarity": comparison.similarity, "eq_db": comparison.eq_db, "dynamics_ratio": comparison.dynamics_ratio,
            "loudness": {"original": _loudness(original), "suspect": _loudness(suspect)},
            "mix": _numbers(found.mix),
            "stems": {name: {"share_before_db": round(s.before_db, 1), "share_after_db": round(s.after_db, 1),
                             **_numbers(s.change)} for name, s in found.stems.items()}},
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("original")
    ap.add_argument("suspect")
    ap.add_argument("--no-stems", action="store_true")
    a = ap.parse_args()
    print(json.dumps(report(load(a.original), load(a.suspect), not a.no_stems), indent=2))


if __name__ == "__main__":
    main()
