"""Tables of the final test set: every method once, with the measures fixed beforehand in EXPERIMENTS.md, section 14.

Usage:  python -m experiments.final

The ranges come from drawing the 100 songs again and again, because the files of one song succeed and fail together.
Added after the results were seen: `rank_same_room`, because `rank` also rewards a method that only hears the room, and
`final_songs.csv`, the share of edits with held-out tools found in each song."""

import csv
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from experiments.development import tool
from experiments.paths import FINAL_PREDICTIONS, RESULTS
from experiments.ranking import ranked_above
from experiments.summarise import Row

METHODS = ("rules", "svm", "forest", "v1", "v2", "v3")
REFERENCE = "v2"
DRAWS = 1000
HELD_OUT = "held-out tools"  # the primary group
ROOMS = ("minster_near", "minster_far", "cathedral")
SAME_ROOM = {"edited, minster": "unedited, minster_near", "edited, cathedral": "unedited, cathedral"}


def is_single(row: Row) -> bool:
    return row["edits"] in ("time_stretch", "pitch_shift")


EDITED: dict[str, Callable[[Row], bool]] = {
    HELD_OUT: lambda r: is_single(r) and (r["set"] == "audacity" or (r["set"] == "tools" and tool(r) == "sox")),
    **{f"tools, {t}": lambda r, t=t: r["set"] == "tools" and tool(r) == t for t in ("librosa", "pedalboard", "ffmpeg", "sox")},
    "Audacity, tempo or pitch": lambda r: r["set"] == "audacity" and is_single(r),
    "Audacity, speed change": lambda r: r["set"] == "audacity" and r["edits"] == "resample",
    "SoX, speed change": lambda r: r["set"] == "resample",
    "two edits, librosa": lambda r: r["set"] == "combined" and tool(r) == "librosa",
    "two edits, sox": lambda r: r["set"] == "combined" and tool(r) == "sox",
    "edited, minster": lambda r: r["set"] == "rooms" and r["edits"] != "" and r["condition"].startswith("minster"),
    "edited, cathedral": lambda r: r["set"] == "rooms" and r["edits"] != "" and r["condition"].startswith("cathedral"),
}
UNEDITED: dict[str, Callable[[Row], bool]] = {
    "unedited, original": lambda r: r["condition"] == "original",
    "unedited, MP3 and export": lambda r: r["condition"] in ("mp3 128", "mp3 320", "export"),
    "unedited, mixing": lambda r: r["set"] == "mixing",
    "unedited, reverb 0.9": lambda r: r["condition"] == "reverb 0.9",
    **{f"unedited, {room}": lambda r, room=room: r["condition"] == room for room in ROOMS},
}


def is_clean(row: Row) -> bool:
    """The files every edited one is compared with: originals, MP3, exports and mixing, but no rooms."""
    return row["edits"] == "" and row["set"] != "rooms"


@dataclass(frozen=True)
class Answers:
    """What one model said, as arrays with one entry per file."""

    score: np.ndarray
    found: np.ndarray
    right: np.ndarray
    clean: np.ndarray
    groups: dict[str, np.ndarray]


def prepare(rows: list[Row]) -> Answers:
    return Answers(
        score=np.array([float(r["score"]) for r in rows]),
        found=np.array([r["found"] != "" for r in rows]),
        right=np.array([set(r["found"].split("|")) == set(r["edits"].split("|")) for r in rows]),
        clean=np.flatnonzero([is_clean(r) for r in rows]),
        groups={name: np.flatnonzero([belongs(r) for r in rows]) for name, belongs in (EDITED | UNEDITED).items()})


def measures(a: Answers, weights: np.ndarray) -> dict[tuple[str, str], float]:
    """`weights` says how often each file counts, so that songs can be drawn again."""
    out = {}
    for name, m in a.groups.items():
        out[name, "flagged"] = float(np.average(a.found[m], weights=weights[m]))
        if name in EDITED:
            out[name, "right_edits"] = float(np.average(a.right[m], weights=weights[m]))
            out[name, "rank"] = ranked_above(a.score[m], a.score[a.clean], weights[m], weights[a.clean])
        if name in SAME_ROOM:
            room = a.groups[SAME_ROOM[name]]
            out[name, "rank_same_room"] = ranked_above(a.score[m], a.score[room], weights[m], weights[room])
    return out


def method_measures(seeds: list[Answers], weights: np.ndarray) -> dict[tuple[str, str], float]:
    results = [measures(answers, weights) for answers in seeds]
    return {k: float(np.mean([r[k] for r in results])) for k in results[0]}


def read_seeds(method: str) -> list[list[Row]]:
    files = sorted(FINAL_PREDICTIONS.glob(f"{method}_seed*.csv")) or [FINAL_PREDICTIONS / f"{method}.csv"]
    seeds = []
    for file in files:
        with file.open(encoding="utf-8") as f:
            seeds.append(list(csv.DictReader(f)))
    return seeds


def write_songs(methods: dict[str, list[Answers]], names: np.ndarray, index: np.ndarray) -> None:
    held_out = methods[REFERENCE][0].groups[HELD_OUT]
    with (RESULTS / "final_songs.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["song", *METHODS])
        for i, name in enumerate(names):
            files = held_out[index[held_out] == i]
            writer.writerow([name, *(round(float(np.mean([a.found[files] for a in methods[m]])), 4) for m in METHODS)])


def main() -> None:
    song = np.array([r["song"] for r in read_seeds("v1")[0]])
    methods = {m: [prepare(rows) for rows in read_seeds(m)] for m in METHODS}
    names, index = np.unique(song, return_inverse=True)
    write_songs(methods, names, index)
    means = {m: method_measures(seeds, np.ones(len(song))) for m, seeds in methods.items()}
    rng = np.random.default_rng(0)
    draws: dict[str, list[dict[tuple[str, str], float]]] = {m: [] for m in METHODS}
    for _ in range(DRAWS):
        weights = np.bincount(rng.integers(0, len(names), len(names)), minlength=len(names))[index].astype(float)
        for m, seeds in methods.items():
            draws[m].append(method_measures(seeds, weights))
    table = []
    for m in METHODS:
        for (group, measure), value in means[m].items():
            drawn = np.array([d[group, measure] for d in draws[m]])
            change = drawn - np.array([d[group, measure] for d in draws[REFERENCE]])
            low, high = np.percentile(drawn, [2.5, 97.5])
            change_low, change_high = np.percentile(change, [2.5, 97.5])
            table.append({"method": m, "seeds": len(methods[m]), "group": group, "measure": measure, "value": round(value, 4),
                          "low95": round(float(low), 4), "high95": round(float(high), 4),
                          f"minus_{REFERENCE}": round(value - means[REFERENCE][group, measure], 4),
                          "minus_low95": round(float(change_low), 4), "minus_high95": round(float(change_high), 4)})
    with (RESULTS / "final_summary.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, table[0].keys())
        writer.writeheader()
        writer.writerows(table)
    for measure in ("flagged", "right_edits", "rank", "rank_same_room"):
        print(f"\n{measure:28s}" + "".join(f"{m:>10}" for m in METHODS))
        for group in EDITED | UNEDITED:
            if (group, measure) in means["v3"]:
                print(f"{group:28s}" + "".join(f"{means[m][group, measure]:10.3f}" for m in METHODS))


if __name__ == "__main__":
    main()
