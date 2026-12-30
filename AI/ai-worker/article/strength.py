"""A1: how small may a change be and still be named?

Usage:  python -m article.strength make|separate|measure|score [--trial]

make      writes 97 versions of every song, each with exactly one change to the full mix, into {split}-strength/
separate  splits them into stems (graphics card, about 3 minutes per song)
measure   asks the program about every version and saves one row per pair next to the histories
score     writes the tables

`--trial` takes the first song of each split. Everything that exists is kept, so a stopped run goes on where it was."""

import argparse
import json
import random
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass

import numpy as np
import soundfile as sf

from article.common import RESULTS, SEED, drawn_again, percentile_90
from article.places import place_row
from edits import HELD_OUT_TOOL, SOURCE_SR, pitch_shift, sox, time_stretch
from experiments.compare_histories import LEVELS, separate_song, write_csv
from experiments.extra_pairs import FULL_MIX, used
from experiments.histories import EXCERPT_SEC, STEMS, Change, compress, crossfaded, equalise, level_db
from experiments.paths import HISTORIES, JOBS
from report import report_from

SPLITS = ("check", "final")
ROWS = HISTORIES / "strength-rows"
BANDS = ("bass", "mid", "treble")
RATIOS = (1.5, 2, 4)
SHARES = (0.9, 0.5)
# from the weakest to the strongest; `both` ways means the same strengths up and down
BOTH = {"gain": (0.25, 0.5, 1, 2, 3, 6), "eq": (0.5, 1, 2, 3, 6), "stem_gain": (0.5, 1, 2, 3, 6, 9),
        "stem_eq": (2, 4, 6, 9, 12), "tempo": (0.1, 0.25, 0.5, 1, 2), "pitch": (5, 10, 25, 50, 100)}
ONE = {"reverb": (30, 24, 18, 12, 6), "stem_reverb": (30, 24, 18, 12, 6), "cut": (0.1, 0.25, 0.5, 1, 2, 4),
       "part_replaced": (0.25, 0.5, 1, 2, 4)}
DEPTHS = (6, 12, 18, 24)
UNITS = {"tempo": "%", "pitch": "cents", "cut": "s", "part_replaced": "s", "reverb": "dB below dry", "stem_reverb": "dB below dry",
         "compression": "dB below the peak"}


@dataclass(frozen=True)
class Turn:
    """What stays the same for all strengths of one song."""

    eq_band: str
    stem: dict[str, str]  # per type of change
    stem_band: str
    cut_at: float
    replaced_at: float


def turns(songs: list[str]) -> dict[str, Turn]:
    """Stems and bands take turns over the songs, in an order that is shuffled once per type."""
    def places(name: str, count: int) -> dict[str, int]:
        order = random.Random(f"{SEED}:strength:{name}").sample(songs, len(songs))
        return {song: i % count for i, song in enumerate(order)}

    eq, stem_band = places("eq", len(BANDS)), places("stem_band", len(BANDS))
    choices = {"stem_gain": STEMS, "stem_eq": STEMS, "stem_reverb": ("drums", "other", "vocals")}
    stems = {kind: places(kind, len(names)) for kind, names in choices.items()}
    out = {}
    for song in songs:
        rng = random.Random(f"{SEED}:strength:{song}")
        stem = {kind: names[stems[kind][song]] for kind, names in choices.items()}
        band = "bass" if stem["stem_eq"] == "bass" else BANDS[stem_band[song]]  # as in histories.py
        out[song] = Turn(BANDS[eq[song]], stem, band, round(rng.uniform(6, EXCERPT_SEC - max(ONE["cut"]) - 6), 1),
                         round(rng.uniform(4, EXCERPT_SEC - max(ONE["part_replaced"]) - 4), 1))
    return out


def with_reverb(y: np.ndarray, below_db: float) -> np.ndarray:
    """SoX makes the reverb alone. Its level over the whole excerpt is set against that of the dry sound."""
    wet = sox(y, SOURCE_SR, "reverb", "-w", "50", "50", "50")[:len(y)]
    return y + wet * 10 ** ((level_db(y) - below_db - level_db(wet)) / 20)


def replaced(y: np.ndarray, other_song: np.ndarray, start: float, length: float) -> np.ndarray:
    """As in histories.py: the foreign part is as loud as the song."""
    a, b = int(start * SOURCE_SR), int((start + length) * SOURCE_SR)
    other = other_song[a:b]
    louder = min(10 ** ((level_db(y) - level_db(other)) / 20), 0.9 / float(np.abs(other).max() + 1e-9))
    return crossfaded([y[:a], other * louder, y[b:]])[:len(y)]


def cut(y: np.ndarray, start: float, length: float) -> np.ndarray:
    return crossfaded([y[:int(start * SOURCE_SR)], y[int((start + length) * SOURCE_SR):]])


Made = tuple[str, dict[str, object], Callable[[], np.ndarray]]  # name, true change with its strength, and how to make it


def versions(stems: dict[str, np.ndarray], other_song: np.ndarray, turn: Turn) -> list[Made]:
    full, tool, sr = sum(stems.values()), HELD_OUT_TOOL, SOURCE_SR
    rows: list[Made] = []

    def add(change: Change, strength: float, direction: str, make: Callable[[], np.ndarray], ratio: float | str = "") -> None:
        name = f"{change.type}-{direction}-{strength}" + (f"-{ratio}to1" if ratio else "")
        rows.append((name, {**asdict(change), "direction": direction, "strength": strength, "ratio": ratio}, make))

    def with_stem(name: str, y: np.ndarray) -> np.ndarray:
        return sum({**stems, name: y}.values())

    for kind, strengths in BOTH.items():
        for way, sign in (("up", 1), ("down", -1)):
            for strength in strengths:
                v, stem = sign * strength, turn.stem.get(kind)
                if kind == "gain":
                    add(Change(kind, v), strength, way, lambda v=v: full * 10 ** (v / 20))
                elif kind == "eq":
                    add(Change(kind, f"{turn.eq_band} {v:+}"), strength, way, lambda v=v: equalise(full, tool, turn.eq_band, v))
                elif kind == "stem_gain":
                    add(Change(kind, v, stem), strength, way, lambda v=v, s=stem: with_stem(s, stems[s] * 10 ** (v / 20)))
                elif kind == "stem_eq":
                    add(Change(kind, f"{turn.stem_band} {v:+}", stem), strength, way,
                        lambda v=v, s=stem: with_stem(s, equalise(stems[s], tool, turn.stem_band, v)))
                elif kind == "tempo":
                    add(Change(kind, round(1 + v / 100, 5)), strength, way, lambda v=v: time_stretch(full, sr, round(1 + v / 100, 5), tool))
                else:
                    add(Change(kind, v / 100), strength, way, lambda v=v: pitch_shift(full, sr, v / 100, tool))
    for ratio in RATIOS:
        for depth in DEPTHS:
            add(Change("compression", f"{depth} dB {ratio}:1"), depth, "", lambda d=depth, r=ratio: compress(full, tool, d, r), ratio)
    for below in ONE["reverb"]:
        add(Change("reverb", below), below, "", lambda b=below: with_reverb(full, b))
    for below in ONE["stem_reverb"]:
        stem = turn.stem["stem_reverb"]
        add(Change("stem_reverb", below, stem), below, "", lambda b=below, s=stem: with_stem(s, with_reverb(stems[s], b)))
    for length in ONE["cut"]:
        add(Change("cut", length, start=turn.cut_at, end=turn.cut_at), length, "", lambda n=length: cut(full, turn.cut_at, n))
    for length in ONE["part_replaced"]:
        add(Change("part_replaced", length, start=turn.replaced_at, end=round(turn.replaced_at + length, 2)), length, "",
            lambda n=length: replaced(full, other_song, turn.replaced_at, n))
    return rows


def make_song(split: str, song: str, other: str, turn: Turn) -> None:
    out = HISTORIES / f"{split}-strength" / song
    if (out / "history.json").exists():
        return
    out.mkdir(parents=True, exist_ok=True)

    def read(folder: str, name: str) -> np.ndarray:
        return sf.read(HISTORIES / split / folder / f"{name}.flac", dtype="float32")[0]

    sf.write(out / f"{FULL_MIX}.flac", read(song, FULL_MIX), SOURCE_SR, subtype="PCM_24")
    entries = [{"id": FULL_MIX, "parent": None, "changes": []}]
    for name, change, make in versions({s: read(song, f"stem-{s}") for s in STEMS}, read(other, FULL_MIX), turn):
        y = make()
        if (peak := float(np.abs(y).max())) > 1:
            raise ValueError(f"{song} {name} clips at {peak:.2f}.")
        sf.write(out / f"{name}.flac", y, SOURCE_SR, subtype="PCM_24")
        entries.append({"id": name, "parent": FULL_MIX, "changes": [change]})
    (out / "history.json").write_text(json.dumps({"song": song, "tool": HELD_OUT_TOOL, "versions": entries}, indent=1), encoding="utf-8")


def true_amount(change: dict) -> float | None:
    """What the program should give as the amount, if it gives one for this type."""
    if change["type"] in ("compression", "reverb", "stem_reverb"):
        return None
    return float(str(change["amount"]).split()[-1])  # an equaliser is written as "treble +4.5"


def pair_row(change: dict, report: dict) -> dict[str, object]:
    """What the program said about a pair with exactly one true change."""
    right = [c for c in report["changes"] if (c["type"], c["stem"]) == (change["type"], change["stem"])]
    true, said = true_amount(change), right[0]["amount"] if right else None
    error = None
    if true is not None and said is not None:
        error = abs(said / true - 1) * 100 if change["type"] == "tempo" else abs(said - true)
    changed = report["changed"] is not None and report["changed"] > 0.5
    return {"type": change["type"], "stem": change["stem"] or "", "amount": change["amount"],
            "names": "; ".join(c["type"] + (f":{c['stem']}" if c["stem"] else "") for c in report["changes"]),
            "confidence": "; ".join(f"{c['confidence']:.2f}" for c in report["changes"]),
            "right": bool(right), "exactly_right": bool(right) and len(report["changes"]) == 1,
            "has_name": bool(report["changes"]), "yes_or_no": report["changed"], "comparable": report["comparable"],
            "noticed": bool(report["changes"]) or changed or not report["comparable"],
            "said_amount": "" if said is None else said, "amount_error": "" if error is None else round(error, 3)}


def measure_version(split: str, song: str, version: dict) -> dict[str, object]:
    folder, change = HISTORIES / f"{split}-strength" / song, version["changes"][0]
    before, after = (sf.read(folder / f"{v}.flac", dtype="float32")[0] for v in (FULL_MIX, version["id"]))
    with np.load(LEVELS / f"{split}-strength__{song}.npz") as file:
        known = [dict(zip(("mix", *STEMS), file[v].astype(np.float64), strict=True)) for v in (FULL_MIX, version["id"])]
    said = report_from(before, after, *known)
    row = {"split": split, "song": song, "version": version["id"], "direction": change["direction"], "strength": change["strength"],
           "ratio": change["ratio"], **pair_row(change, said)}
    where = place_row(change["type"], (change["start"], change["end"]), said["regions"]) if change["start"] is not None else {}
    return row | {k: where.get(k, "") for k in ("true_start", "true_end", "places", "start", "start_error", "overlap")}


def measure_song(split: str, song: str) -> None:
    out = ROWS / f"{split}__{song}.json"
    if out.exists():
        return
    out.parent.mkdir(exist_ok=True)
    entries = json.loads((HISTORIES / f"{split}-strength" / song / "history.json").read_text(encoding="utf-8"))["versions"]
    out.write_text(json.dumps([measure_version(split, song, v) for v in entries if v["parent"]]), encoding="utf-8")


def reached(shares: list[float], needed: float) -> int | None:
    """The first strength from which every share is high enough. `shares` go from the weakest to the strongest."""
    first = None
    for i in reversed(range(len(shares))):
        if shares[i] < needed:
            break
        first = i
    return first


def cells() -> list[tuple[str, str, float | str, tuple[float, ...]]]:
    """Type, direction, ratio and strengths, in the order of the tables."""
    out: list[tuple[str, str, float | str, tuple[float, ...]]] = []
    for kind in ("gain", "eq", "compression", "reverb", "stem_gain", "stem_eq", "stem_reverb", "cut", "part_replaced", "tempo", "pitch"):
        if kind in BOTH:
            out += [(kind, way, "", BOTH[kind]) for way in ("up", "down")]
        elif kind == "compression":
            out += [(kind, "", ratio, DEPTHS) for ratio in RATIOS]
        else:
            out.append((kind, "", "", ONE[kind]))
    return out


def score() -> None:
    rows = [r for f in sorted(ROWS.glob("*.json")) for r in json.loads(f.read_text(encoding="utf-8"))]
    table, limits = [], []
    for kind, way, ratio, strengths in cells():
        shares: dict[str, list[float]] = {"right": [], "exactly_right": [], "noticed": []}
        unit = UNITS.get(kind, "dB")
        for strength in strengths:
            here = [r for r in rows if (r["type"], r["direction"], r["ratio"], r["strength"]) == (kind, way, ratio, strength)]
            songs = [r["song"] for r in here]
            line: dict[str, object] = {"type": kind, "direction": way, "ratio": ratio, "strength": strength, "unit": unit,
                                       "songs": len(set(songs)), "pairs": len(here)}
            for measure in (*shares, "has_name"):
                value, low, high = drawn_again([r[measure] for r in here], songs)
                line |= {measure: value, f"{measure}_low95": low, f"{measure}_high95": high}
                if measure in shares:
                    shares[measure].append(value)
            for name in ("amount_error", "start_error"):
                errors = [(float(r[name]), r["song"]) for r in here if r[name] != "" and r["right"]]
                for part, statistic in (("median", np.median), ("90_percent", percentile_90)):
                    value, low, high = drawn_again(*zip(*errors, strict=True), statistic) if errors else ("", "", "")
                    line |= {f"{name}_{part}": value, f"{name}_{part}_low95": low, f"{name}_{part}_high95": high}
                line[f"{name}_pairs"] = len(errors)
            table.append(line)
        for measure, values in shares.items():
            for needed in SHARES:
                first = reached(values, needed)
                limits.append({"type": kind, "direction": way, "ratio": ratio, "measure": measure, "share_needed": needed,
                               "smallest_strength": "not reached" if first is None else strengths[first], "unit": unit,
                               "weakest_tested": strengths[0], "strongest_tested": strengths[-1]})
    write_csv(RESULTS / "strength_changes_pairs.csv", rows)
    write_csv(RESULTS / "strength_changes_summary.csv", table)
    write_csv(RESULTS / "strength_changes_limits.csv", limits)
    print(len(rows), "pairs of", len({r["song"] for r in rows}), "songs")
    for line in limits:
        if line["measure"] == "right":
            print(*(line[k] for k in ("type", "direction", "ratio", "share_needed", "smallest_strength", "unit")))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("make", "separate", "measure", "score"))
    ap.add_argument("--trial", action="store_true")
    a = ap.parse_args()
    songs = {split: used(split) for split in SPLITS}
    turn = turns([song for names in songs.values() for song in names])
    jobs = [(split, song, names[(i + 1) % len(names)]) for split, names in songs.items() for i, song in enumerate(names)
            if i == 0 or not a.trial]
    if a.step == "score":
        score()
    elif a.step == "separate":
        for split, song, _ in jobs:
            separate_song(f"{split}-strength", song)
            print(split, song, flush=True)
    else:
        with ProcessPoolExecutor(JOBS) as pool:
            waiting = [pool.submit(make_song, split, song, other, turn[song]) if a.step == "make" else pool.submit(measure_song, split, song)
                       for split, song, other in jobs]
            for job in waiting:
                job.result()


if __name__ == "__main__":
    main()
