"""A1, afterwards: why are some changes not named although they are large enough to hear or to measure?

Usage:  python -m article.reasons

Asks again about some strengths of `article.strength` and saves what its answers leave out: the value that the
program measured, and which of its two sets of rules it used. Added after the results of A1 were seen."""

import csv
import json
from concurrent.futures import ProcessPoolExecutor

import librosa
import numpy as np
import soundfile as sf

from article.common import RESULTS
from article.strength import FULL_MIX, SPLITS, true_amount
from classify import SEVERAL_RULES, SURE, difference_clues, load_rules, named_changes, probability, song_clues, stem_clues
from compare import SR as COMPARE_SR
from compare import compare_aligned
from experiments.compare_histories import LEVELS, write_csv
from experiments.extra_pairs import used
from experiments.histories import STEMS
from experiments.paths import HISTORIES, JOBS
from measures import SR
from report import Analysis, analyse

ASKED = {"gain": (0.5, 1), "cut": (0.5, 1), "tempo": (0.5, 1), "pitch": (10, 25), "stem_gain": (2, 3, 6, 9)}


def measured(kind: str, stem: str | None, found: Analysis) -> float:
    """In the unit of the true amount: dB, seconds, semitones, or a tempo ratio."""
    if kind == "tempo":
        return found.comparison.tempo_ratio
    if kind == "pitch":
        return found.comparison.pitch_semitones
    if kind == "cut":
        return max((c.missing for c in found.comparison.cuts), key=abs, default=0.0)
    gains = {name: s.change.gain_db for name, s in found.stems.items() if s.present}
    others = [g for name, g in gains.items() if name != stem]
    return float(np.median(others)) if stem is None else gains.get(stem, np.nan) - float(np.median(others or [found.mix.gain_db]))


def ask_song(split: str, song: str) -> list[dict[str, object]]:
    folder, out = HISTORIES / f"{split}-strength" / song, []
    sounds: dict[str, np.ndarray] = {}
    with np.load(LEVELS / f"{split}-strength__{song}.npz") as file:
        for version in json.loads((folder / "history.json").read_text(encoding="utf-8"))["versions"]:
            wanted = version["id"] == FULL_MIX or version["changes"][0]["strength"] in ASKED.get(version["changes"][0]["type"], ())
            if not wanted:
                continue
            y = sf.read(folder / f"{version['id']}.flac", dtype="float32")[0]
            sounds[version["id"]] = librosa.resample(y, orig_sr=SR, target_sr=COMPARE_SR)
            if version["id"] == FULL_MIX:
                continue
            change = version["changes"][0]
            levels = [dict(zip(("mix", *STEMS), file[v].astype(np.float64), strict=True)) for v in (FULL_MIX, version["id"])]
            found = analyse(*levels, *compare_aligned(sounds[FULL_MIX], sounds.pop(version["id"])))
            clues = song_clues(found.comparison, found.mix, found.stems)
            each = {name: stem_clues(name, found.comparison, found.mix, found.stems) for name in found.stems}
            several = probability(load_rules(SEVERAL_RULES)["several_steps"], difference_clues(clues, each))
            one_step = named_changes(clues, each, load_rules()["with_stems"])
            out.append({"split": split, "song": song, "version": version["id"], "type": change["type"], "stem": change["stem"] or "",
                        "strength": change["strength"], "true_amount": true_amount(change),
                        "measured": round(measured(change["type"], change["stem"], found), 4),
                        "rules_for_several_steps": several > SURE,
                        "right_with_rules_for_one_step": (change["type"], change["stem"]) in [n[:2] for n in one_step]})
    return out


def main() -> None:
    with ProcessPoolExecutor(JOBS) as pool:
        waiting = [pool.submit(ask_song, split, song) for split in SPLITS for song in used(split)]
        rows = [row for job in waiting for row in job.result()]
    with (RESULTS / "strength_changes_pairs.csv").open(encoding="utf-8") as file:
        named = {(r["song"], r["version"]): r["right"] == "True" for r in csv.DictReader(file)}
    rows = [row | {"named": named[str(row["song"]), str(row["version"])]} for row in rows]
    write_csv(RESULTS / "strength_changes_reasons.csv", rows)
    for kind, strengths in ASKED.items():
        for strength in strengths:
            here = [r for r in rows if (r["type"], r["strength"]) == (kind, strength)]
            error = np.abs([r["measured"] - r["true_amount"] for r in here])
            print(kind, strength, len(here), "pairs, named", sum(r["named"] for r in here), "median error", round(float(np.nanmedian(error)), 4),
                  "90 %", round(float(np.nanpercentile(error, 90)), 4), "several", sum(r["rules_for_several_steps"] for r in here),
                  "right with one step", sum(r["right_with_rules_for_one_step"] for r in here))


if __name__ == "__main__":
    main()
