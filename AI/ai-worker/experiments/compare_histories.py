"""Fits and tests the naming of changes on the version histories of histories.py.

Usage:  python -m experiments.compare_histories path/to/musdb18 separate|measure|fit|score [--split tune check]

separate  splits every version into stems and keeps their levels (graphics card, about 50 s per song)
measure   lines up every version with its parent and saves the clues
fit       fits change_rules.json on the 20 tuning songs only
score     compares three methods on the 20 check songs: with stems, with the mix only, and one threshold per type"""

import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

import measures
from classify import RULES, SCOPES, SONG_TYPES, STEM_TYPES, SURE, Clues, classify, probability, song_clues, stem_clues
from compare import SR, compare_aligned
from experiments.histories import COUNTS, songs_of
from experiments.paths import HISTORIES, JOBS, RESULTS
from report import MIN_SHARED, Analysis, analyse, tables

LEVELS, CLUES = HISTORIES / "levels", HISTORIES / "clues"
STEMS = ("drums", "bass", "other", "vocals")
FOLDS = 5
RESAMPLES = 2000
# the one clue a simple rule would look at
SIMPLE = {"cut": "cut", "part_replaced": "replaced", "tempo": "tempo", "pitch": "pitch", "gain": "gain", "eq": "eq",
          "compression": "squeeze", "reverb": "fill", "stem_added": "unexplained", "stem_removed": "unexplained",
          "stem_gain": "unexplained", "stem_eq": "unexplained", "stem_reverb": "fill"}
Pair = dict[str, object]


def used_songs(split: str, musdb: Path) -> list[str]:
    names = (p.name.removesuffix(".stem.mp4") for p in songs_of(split, musdb))
    return [n for n in names if (HISTORIES / split / n / "history.json").exists()][:COUNTS.get(split)]


def separate_song(split: str, song: str) -> None:
    out = LEVELS / f"{split}__{song}.npz"
    if out.exists():
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    folder = HISTORIES / split / song
    versions = json.loads((folder / "history.json").read_text(encoding="utf-8"))["versions"]
    np.savez(out, **{v["id"]: np.stack(list(tables(sf.read(folder / f"{v['id']}.flac", dtype="float32")[0]).values()))
                     .astype(np.float16) for v in versions})


def measure_song(split: str, song: str) -> None:
    folder = HISTORIES / split / song
    versions = json.loads((folder / "history.json").read_text(encoding="utf-8"))["versions"]
    measure_pairs(split, song, folder, split, [(v["id"], v["parent"], v["id"], v["changes"]) for v in versions if v["parent"]])


def measure_pairs(name: str, song: str, folder: Path, levels: str, wanted: list[tuple[str, str, str, list[dict]]]) -> None:
    """Saves the clues of the wanted pairs (name, old version, new version, true changes) under the name of a split."""
    out = CLUES / f"{name}__{song}.json"
    if out.exists():
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    audio, stored = {}, {}
    with np.load(LEVELS / f"{levels}__{song}.npz") as file:
        for version in {v for _, old, new, _ in wanted for v in (old, new)}:
            stored[version] = dict(zip(("mix", *STEMS), file[version].astype(np.float64), strict=True))
            y = sf.read(folder / f"{version}.flac", dtype="float32")[0]
            audio[version] = librosa.resample(y, orig_sr=measures.SR, target_sr=SR)
    pairs = []
    for pair, old, new, true in wanted:
        comparison, alignment = compare_aligned(audio[old], audio[new])
        found = analyse(stored[old], stored[new], comparison, alignment)
        pairs.append({"split": name, "song": song, "version": pair, "true": true, "shared": found.shared, **clues_of(found),
                      "measured": measured(found)})
    out.write_text(json.dumps(pairs), encoding="utf-8")


def comparable(pair: Pair) -> bool:
    """Pairs that share too little get no names in the program. The pairs of the first test have no such number."""
    return float(pair.get("shared", 1.0)) >= MIN_SHARED


def clues_of(found: Analysis) -> dict[str, object]:
    c, mix, stems = found.comparison, found.mix, found.stems
    return {"with_stems": song_clues(c, mix, stems), "mix_only": song_clues(c, mix, {}),
            "stems": {name: stem_clues(name, c, mix, stems) for name in stems}}


def measured(found: Analysis) -> dict[str, float | None]:
    """The amounts a report would give, for every type, whether or not the change is reported."""
    always = {"start": 9.0, "weights": {}}
    rules = {"with_stems": dict.fromkeys(SCOPES, always)}
    return {f.type if f.stem is None else f"{f.type}:{f.stem}": f.amount
            for f in classify(found.comparison, found.mix, found.stems, rules)}


def load_pairs(split: str) -> list[Pair]:
    return [p for f in sorted(CLUES.glob(f"{split}__*.json")) for p in json.loads(f.read_text(encoding="utf-8"))]


def truth(pair: Pair, kind: str, stem: str | None = None) -> bool:
    return any(c["type"] == kind and stem in (None, c["stem"]) for c in pair["true"])


def examples(pairs: list[Pair], method: str, kind: str) -> tuple[list[Clues], np.ndarray, np.ndarray]:
    """Clues, right answers and song names. With stems, every stem is an example of its own."""
    if method == "with_stems" and kind in STEM_TYPES:
        rows = [(p["stems"][s], truth(p, kind, s), p["song"]) for p in pairs for s in STEMS]
    else:
        rows = [(p[method], truth(p, kind), p["song"]) for p in pairs]
    clues, right, songs = zip(*rows, strict=True)
    return list(clues), np.array(right), np.array(songs)


def fit_rule(clues: list[Clues], right: np.ndarray, class_weight: str | None = None) -> dict[str, object]:
    names = list(clues[0])
    x = np.array([[c[n] for n in names] for c in clues])
    scaler = StandardScaler().fit(x)
    model = LogisticRegression(C=1.0, max_iter=5000, class_weight=class_weight).fit(scaler.transform(x), right)
    weights = model.coef_[0] / scaler.scale_
    return {"start": round(float(model.intercept_[0] - weights @ scaler.mean_), 5),
            "weights": {n: round(float(w), 5) for n, w in zip(names, weights, strict=True)}}


def fit_simple(clues: list[Clues], right: np.ndarray, name: str) -> dict[str, object]:
    """The threshold on one clue with the best F1, written as a very steep rule."""
    values = np.array([c[name] for c in clues])
    limits = np.unique(values)

    def f1(limit: float) -> float:
        said = values >= limit
        return 2 * (said & right).sum() / (said.sum() + right.sum())

    limit = max(limits, key=f1)
    return {"start": round(float(-1000 * limit), 5) + 0.01, "weights": {name: 1000.0}}


def fit_all(pairs: list[Pair]) -> dict[str, dict]:
    rules: dict[str, dict] = {"with_stems": {}, "mix_only": {}, "simple": {}}
    for kind in SCOPES:
        for method in ("with_stems", "mix_only"):
            clues, right, _ = examples(pairs, method, kind)
            rules[method][kind] = fit_rule(clues, right)
        clues, right, _ = examples(pairs, "mix_only", kind)
        rules["simple"][kind] = fit_simple(clues, right, SIMPLE[kind])
    return rules


def answer(pair: Pair, rules: dict[str, dict], method: str) -> dict[str, float]:
    """Probability of every type, and of every stem for the types that concern one."""
    clues = pair["mix_only"] if method == "simple" else pair[method]
    if method != "with_stems":
        return {kind: probability(rules[method][kind], clues) for kind in SCOPES}
    out = {kind: probability(rules[method][kind], clues) for kind in SONG_TYPES}
    return out | {f"{kind}:{s}": probability(rules[method][kind], pair["stems"][s]) for kind in STEM_TYPES for s in STEMS}


def cross_validated(pairs: list[Pair]) -> list[tuple[Pair, dict[str, dict[str, float]]]]:
    """Answers for every tuning song from rules fitted without it."""
    songs = sorted({str(p["song"]) for p in pairs})
    out = []
    for fold in range(FOLDS):
        left_out = set(songs[fold::FOLDS])
        rules = fit_all([p for p in pairs if p["song"] not in left_out])
        out += [(p, {m: answer(p, rules, m) for m in rules}) for p in pairs if p["song"] in left_out]
    return out


def said(answers: dict[str, float], with_names: bool = False) -> set[str]:
    return {k if with_names else k.split(":")[0] for k, p in answers.items() if p > SURE}


def summarise(answered: list[tuple[Pair, dict[str, dict[str, float]]]], split: str) -> list[dict[str, object]]:
    rows = []
    songs = np.array([p["song"] for p, _ in answered])

    def share(ok: list[bool]) -> tuple[float, float, float]:
        """With a 95 % range from drawing the songs again and again."""
        values = {s: np.array(ok)[songs == s] for s in np.unique(songs)}
        rng, names = np.random.default_rng(0), list(values)
        draws = [np.concatenate([values[names[i]] for i in rng.integers(0, len(names), len(names))]).mean()
                 for _ in range(RESAMPLES)]
        return float(np.mean(ok)), *(float(q) for q in np.percentile(draws, [2.5, 97.5]))

    for method in ("with_stems", "mix_only", "simple"):
        def row(what: str, n: int, value: float, low: float | str = "", high: float | str = "", wrong: int | str = "") -> None:
            rows.append({"split": split, "method": method, "what": what, "pairs": n, "share": round(value, 4),  # noqa: B023
                         "low": low if low == "" else round(float(low), 4), "high": high if high == "" else round(float(high), 4),
                         "wrongly_said": wrong})

        got = [(p, said(a[method])) for p, a in answered]
        true_types = [{c["type"] for c in p["true"]} for p, _ in got]
        true_scopes = [{SCOPES[t] for t in types} for types in true_types]
        exact = share([g == t for (_, g), t in zip(got, true_types, strict=True)])
        row("all types exactly right", len(got), *exact)
        scope = share([{SCOPES[k] for k in g} == t for (_, g), t in zip(got, true_scopes, strict=True)])
        row("edit, mix, master exactly right", len(got), *scope)
        if method == "with_stems":
            named = [said(a[method], with_names=True) == {c["type"] + (f":{c['stem']}" if c["stem"] else "") for c in p["true"]}
                     for p, a in answered]
            row("all types and stems exactly right", len(got), *share(named))
        same = [not g for (p, g) in got if not p["true"]]
        row("nothing said about unchanged files", len(same), float(np.mean(same)))
        for kind in SCOPES:
            has = [kind in t for t in true_types]
            hit = [kind in g for (_, g), h in zip(got, has, strict=True) if h]
            row(kind, len(hit), float(np.mean(hit)), wrong=sum(kind in g for (_, g), h in zip(got, has, strict=True) if not h))
    return rows


def amounts(answered: list[tuple[Pair, dict[str, dict[str, float]]]], split: str) -> list[dict[str, object]]:
    """How far the reported amounts are from the true ones, where the change was found."""
    errors: dict[str, list[float]] = {}
    for pair, answers in answered:
        found = said(answers["with_stems"], with_names=True)
        for c in pair["true"]:
            key = c["type"] + (f":{c['stem']}" if c["stem"] else "")
            value = pair["measured"].get(key)
            if key not in found or value is None or c["amount"] is None:
                continue
            true = float(str(c["amount"]).split()[-1])  # an equaliser is written as "treble +4.5"
            errors.setdefault(c["type"], []).append(abs(value / true - 1) * 100 if c["type"] == "tempo" else abs(value - true))
    units = {"tempo": "percent", "pitch": "semitones", "cut": "seconds", "part_replaced": "seconds"}
    return [{"split": split, "type": kind, "changes": len(v), "unit": units.get(kind, "dB"),
             "median_error": round(float(np.median(v)), 3), "error_90_percent": round(float(np.percentile(v, 90)), 3)}
            for kind, v in errors.items()]


def confidence(answered: list[tuple[Pair, dict[str, dict[str, float]]]], split: str) -> list[dict[str, object]]:
    """Of the changes reported with a certain confidence, how many are true?"""
    claims = [(p, truth(pair, kind.split(":")[0], kind.partition(":")[2] or None))
              for pair, answers in answered for kind, p in answers["with_stems"].items() if p > SURE]
    chance, right = (np.array(v) for v in zip(*claims, strict=True))
    rows = []
    for low, high in ((0.5, 0.7), (0.7, 0.9), (0.9, 0.99), (0.99, 1.01)):
        here = (chance >= low) & (chance < high)
        rows.append({"split": split, "from": low, "to": min(high, 1.0), "claims": int(here.sum()),
                     "mean_confidence": round(float(chance[here].mean()), 3), "true": round(float(right[here].mean()), 3)})
    return rows


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def pair_row(pair: Pair, answers: dict[str, dict[str, float]]) -> dict[str, object]:
    def text(change: dict) -> str:
        return change["type"] + (f":{change['stem']}" if change["stem"] else "") + (
            f"={change['amount']}" if change["amount"] is not None else "")

    found = answers["with_stems"]
    return {"split": pair["split"], "song": pair["song"], "version": pair["version"],
            "true": "; ".join(text(c) for c in pair["true"]),
            "found": "; ".join(f"{k}={pair['measured'].get(k)}" for k in sorted(said(found, with_names=True))),
            "confidence": "; ".join(f"{found[k]:.2f}" for k in sorted(said(found, with_names=True))),
            "mix_only": "; ".join(sorted(said(answers["mix_only"]))), "simple": "; ".join(sorted(said(answers["simple"])))}


def show(rows: list[dict[str, object]]) -> None:
    for r in rows:
        print(f"{r['split']:6} {r['method']:11} {r['what']:36} {r['pairs']:4} {r['share']:.3f} {r['low']} {r['high']} {r['wrongly_said']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("musdb", type=Path)
    ap.add_argument("step", choices=("separate", "measure", "fit", "score"))
    ap.add_argument("--split", nargs="+", choices=(*COUNTS, "final"), default=list(COUNTS), help="for separate and measure")
    a = ap.parse_args()
    songs = [(split, song) for split in a.split for song in used_songs(split, a.musdb)]
    if a.step == "separate":
        for split, song in songs:
            separate_song(split, song)
            print(split, song, flush=True)
    elif a.step == "measure":
        with ProcessPoolExecutor(min(JOBS, 6)) as pool:
            list(pool.map(measure_song, *zip(*songs, strict=True)))
    elif a.step == "fit":
        pairs = load_pairs("tune")
        RULES.write_text(json.dumps(fit_all(pairs), indent=1) + "\n", encoding="utf-8")
        show(summarise(cross_validated(pairs), "tune"))
    else:
        rules = json.loads(RULES.read_text(encoding="utf-8"))
        check = [(p, {m: answer(p, rules, m) for m in rules}) for p in load_pairs("check")]
        tune = cross_validated(load_pairs("tune"))
        rows = summarise(tune, "tune") + summarise(check, "check")
        write_csv(RESULTS / "history_summary.csv", rows)
        write_csv(RESULTS / "history_pairs.csv", [pair_row(p, answers) for p, answers in [*tune, *check]])
        write_csv(RESULTS / "history_amounts.csv", amounts(tune, "tune") + amounts(check, "check"))
        write_csv(RESULTS / "history_confidence.csv", confidence(tune, "tune") + confidence(check, "check"))
        show(rows)


if __name__ == "__main__":
    main()
