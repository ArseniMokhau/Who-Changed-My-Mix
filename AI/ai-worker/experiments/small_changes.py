"""Does the direct rule for tempo, pitch and cuts name small changes without flagging harmless copies?

Usage:  python -m experiments.small_changes tuning|make|separate|measure|score [--part 1/2]

tuning    prints what the tuning songs measure where nothing of this type was changed; the limits come from this
make      writes 40 s of 100 songs that the comparison has never seen (RWC), with small changes and as harmless copies
separate  splits them into stems (graphics card); `--part` shares the songs between processes
measure   asks the program once about every version
score     compares the old program (learned rules alone) with the new one on the same answers"""

import argparse
import json
import random
from concurrent.futures import ProcessPoolExecutor
from functools import partial

import numpy as np
import soundfile as sf

from article.common import drawn_again
from article.strength import cut
from classify import MEASURED_LIMITS, SURE
from edits import HELD_OUT_TOOL, SOURCE_SR, pitch_shift, time_stretch
from experiments.compare_histories import CLUES, LEVELS, separate_song, write_csv
from experiments.extra_pairs import FULL_MIX, HARMLESS, Edit, recode
from experiments.histories import EXCERPT_SEC, PEAK, SEED, STEMS
from experiments.paths import FINAL_DATA, HISTORIES, JOBS, RESULTS
from report import report_from

SPLIT = "small"
SONGS = FINAL_DATA / "songs"
ROWS = HISTORIES / "small-rows"
TUNING = ("tune", "tune-extra", "tune-mixed")
CUTS = (0.1, 0.25, 0.5, 1, 2, 4)  # seconds
BOTH_WAYS = {"tempo": (0.1, 0.25, 0.5, 1, 2), "pitch": (5, 10, 25, 50, 100)}  # percent and cents
STRENGTHS = {"cut": CUTS, **BOTH_WAYS}
UNITS = {"cut": "s", "tempo": "%", "pitch": "cents"}
COPIES = HARMLESS["final"] | {"vorbis-160": partial(recode, "vorbis", 160)}
MOST_EXTRA_ALARMS = 0.01  # the fix is only merged when it flags at most this share of harmless copies on top


def tuning() -> None:
    for kind, limit in MEASURED_LIMITS.items():
        for name in ("harmless", "other changes"):
            values = [pair["with_stems"][kind] for split in TUNING for file in sorted(CLUES.glob(f"{split}__*.json"))
                      for pair in json.loads(file.read_text(encoding="utf-8"))
                      if kind not in {c["type"] for c in pair["true"]} and "speed" not in pair["version"]
                      and (not pair["true"]) == (name == "harmless")]
            print(f"{kind}, {name}: {len(values)} pairs, largest {max(values)}, limit {limit}")


def versions(full: np.ndarray, cut_at: float) -> dict[str, tuple[dict[str, object] | None, Edit]]:
    """Name, true change (none for a harmless copy) and how to make it."""
    out: dict[str, tuple[dict[str, object] | None, Edit]] = {f"harmless-{name}": (None, edit) for name, edit in COPIES.items()}
    for length in CUTS:
        out[f"cut-{length}"] = {"type": "cut", "strength": length}, partial(cut, start=cut_at, length=length)
    for sign, way in ((1, "up"), (-1, "down")):
        for percent in BOTH_WAYS["tempo"]:
            out[f"tempo-{way}-{percent}"] = {"type": "tempo", "strength": percent}, partial(
                time_stretch, sr=SOURCE_SR, rate=round(1 + sign * percent / 100, 5), tool=HELD_OUT_TOOL)
        for cents in BOTH_WAYS["pitch"]:
            out[f"pitch-{way}-{cents}"] = {"type": "pitch", "strength": cents}, partial(
                pitch_shift, sr=SOURCE_SR, steps=sign * cents / 100, tool=HELD_OUT_TOOL)
    return out


def make_song(song: str) -> None:
    out = HISTORIES / SPLIT / song
    if (out / "history.json").exists():
        return
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(f"{SEED}:small:{song}")
    y = sf.read(SONGS / f"{song}.wav", dtype="float32")[0]
    size = EXCERPT_SEC * SOURCE_SR
    spare = len(y) - size
    margin = min(size // 4, spare // 4)  # not the silence at the start or the end; less in short songs
    start = rng.randrange(margin, spare - margin)
    full = y[start:start + size]
    full = full * PEAK / np.abs(full).max()
    sf.write(out / f"{FULL_MIX}.flac", full, SOURCE_SR, subtype="PCM_24")
    entries: list[dict[str, object]] = [{"id": FULL_MIX, "change": None}]
    for name, (change, edit) in versions(full, round(rng.uniform(6, EXCERPT_SEC - max(CUTS) - 6), 1)).items():
        made = edit(y=full) if change else edit(full)
        if (peak := float(np.abs(made).max())) > 1:
            raise ValueError(f"{song} {name} clips at {peak:.2f}.")
        if change and np.array_equal(made, full):
            raise ValueError(f"{song} {name} is an unedited copy.")
        sf.write(out / f"{name}.flac", made, SOURCE_SR, subtype="PCM_24")
        entries.append({"id": name, "change": change})
    (out / "history.json").write_text(json.dumps({"song": song, "start": start / SOURCE_SR, "versions": entries}, indent=1), encoding="utf-8")


def measure_song(song: str) -> None:
    out = ROWS / f"{song}.json"
    if out.exists():
        return
    folder, rows = HISTORIES / SPLIT / song, []
    with np.load(LEVELS / f"{SPLIT}__{song}.npz") as file:
        def heard(version: str) -> tuple[np.ndarray, dict[str, np.ndarray]]:
            levels = dict(zip(("mix", *STEMS), file[version].astype(np.float64), strict=True))
            return sf.read(folder / f"{version}.flac", dtype="float32")[0], levels

        original, before = heard(FULL_MIX)
        for version in json.loads((folder / "history.json").read_text(encoding="utf-8"))["versions"][1:]:
            suspect, after = heard(version["id"])
            said = report_from(original, suspect, before, after)
            rows.append({"song": song, "version": version["id"], "change": version["change"],
                         "answer": {name: said[name] for name in ("changes", "changed", "comparable", "regions")},
                         "tempo_ratio": said["metrics"]["tempo_ratio"], "pitch_semitones": said["metrics"]["pitch_semitones"]})
    out.write_text(json.dumps(rows), encoding="utf-8")


def pair_row(row: dict) -> dict[str, object]:
    """The old program is the learned rules alone: the direct rule only adds names, it never takes one away."""
    answer, change = row["answer"], row["change"] or {}
    learned = [c["type"] for c in answer["changes"] if not c["measured"]]
    direct = [c["type"] for c in answer["changes"] if c["measured"]]
    kind = change.get("type", "harmless")
    suspicious = answer["changed"] > SURE or not answer["comparable"]
    return {"song": row["song"], "version": row["version"], "type": kind, "strength": change.get("strength", ""),
            "learned_names": "; ".join(learned), "measured_names": "; ".join(direct),
            "right_old": kind in learned, "right_new": kind in learned + direct,
            "named_old": bool(learned), "named_new": bool(learned + direct),
            "flagged_old": bool(learned) or suspicious, "flagged_new": bool(learned + direct) or suspicious,
            "wrong_measured_name": any(name != kind for name in direct),
            "measured_tempo_ratio": row["tempo_ratio"], "measured_semitones": row["pitch_semitones"],
            "measured_cuts": "; ".join(str(c["missing"]) for c in answer["regions"]["cuts"])}


def with_ranges(rows: list[dict], names: tuple[str, ...]) -> dict[str, object]:
    songs, out = [r["song"] for r in rows], {}
    for name in names:
        value, low, high = drawn_again([r[name] for r in rows], songs)
        out |= {name: value, f"{name}_low95": low, f"{name}_high95": high}
    old, new = names[0], names[1]
    value, low, high = drawn_again([r[new] - r[old] for r in rows], songs)
    return out | {"difference": value, "difference_low95": low, "difference_high95": high}


def score() -> None:
    rows = [pair_row(r) for f in sorted(ROWS.glob("*.json")) for r in json.loads(f.read_text(encoding="utf-8"))]
    write_csv(RESULTS / "small_changes_pairs.csv", rows)
    named = []
    for kind, strengths in STRENGTHS.items():
        for strength in strengths:
            here = [r for r in rows if (r["type"], r["strength"]) == (kind, strength)]
            named.append({"type": kind, "strength": strength, "unit": UNITS[kind], "pairs": len(here),
                          **with_ranges(here, ("right_old", "right_new")), "wrong_measured_names": sum(r["wrong_measured_name"] for r in here)})
    write_csv(RESULTS / "small_changes_named.csv", named)
    alarms = []
    for copy in ("all", *COPIES):
        here = [r for r in rows if r["type"] == "harmless" and copy in ("all", r["version"].removeprefix("harmless-"))]
        for measure in ("named", "flagged"):
            line = with_ranges(here, (f"{measure}_old", f"{measure}_new"))
            alarms.append({"copy": copy, "measure": measure, "pairs": len(here), **{k.removeprefix(f"{measure}_"): v for k, v in line.items()}})
    write_csv(RESULTS / "small_changes_false_alarms.csv", alarms)
    for line in named:
        print(line["type"], line["strength"], line["unit"], line["pairs"], "old", line["right_old"], "new", line["right_new"],
              line["right_new_low95"], line["right_new_high95"], "wrong names", line["wrong_measured_names"])
    for line in alarms:
        print("harmless", *line.values())
    extra = max(line["difference"] for line in alarms[:2])
    print("extra alarms", extra, "->", "merge" if extra <= MOST_EXTRA_ALARMS else "DO NOT MERGE")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("tuning", "make", "separate", "measure", "score"))
    ap.add_argument("--part", default="1/1")
    a = ap.parse_args()
    songs = sorted(f.stem for f in SONGS.glob("*.wav"))
    part, parts = (int(n) for n in a.part.split("/"))
    if a.step == "tuning":
        tuning()
    elif a.step == "score":
        score()
    elif a.step == "separate":
        for song in songs[part - 1::parts]:
            separate_song(SPLIT, song)
            print(song, flush=True)
    else:
        ROWS.mkdir(exist_ok=True)
        with ProcessPoolExecutor(min(JOBS, 6)) as pool:
            list(pool.map(make_song if a.step == "make" else measure_song, songs[part - 1::parts]))


if __name__ == "__main__":
    main()
