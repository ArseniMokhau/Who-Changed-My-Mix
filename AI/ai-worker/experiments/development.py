"""Compares versions on the development test files.

Usage:  python -m experiments.development v2 v3 v4_phase v5_engines     (every seed with saved predictions)
        python -m experiments.development rules svm forest v1 v2 v3   (methods without seeds work too)

`flagged` and `right_edits` use each model's own thresholds. `rank` does not depend on them: the chance that an edited
file scores higher than an unedited one. Unedited are the originals, MP3 copies, Audacity exports, mixing and ordinary
rooms; the train station is shown on its own. The table also counts the songs behind the false alarms, because one song
appears in 14 unedited files. Choose versions with `ranking.py`, not here."""

import csv
import sys
from collections.abc import Callable

import numpy as np

from experiments.paths import PREDICTIONS, RESULTS
from experiments.ranking import ranked_above
from experiments.summarise import Row, read_predictions

ROOMS = ("auditorium", "gym", "reverb 0.9", "station")


def tool(row: Row) -> str:
    return row["condition"].split()[-1]


def is_unedited(row: Row) -> bool:
    """The songs themselves appear in two sets; they are counted once."""
    return row["edits"] == "" and row["condition"] != "station" and (row["set"], row["condition"]) != ("indist", "original")


GROUPS: dict[str, Callable[[Row], bool]] = {
    **{f"tools, {t}": lambda r, t=t: r["set"] == "tools" and tool(r) == t for t in ("librosa", "pedalboard", "ffmpeg", "sox")},
    "Audacity, tempo or pitch": lambda r: r["set"] == "audacity" and r["edits"] in ("time_stretch", "pitch_shift"),
    "Audacity, speed change": lambda r: r["set"] == "audacity" and r["edits"] == "resample",
    "SoX, speed change": lambda r: r["set"] == "resample",
    "two edits, librosa": lambda r: r["set"] == "combined" and tool(r) == "librosa",
    "two edits, sox": lambda r: r["set"] == "combined" and tool(r) == "sox",
    "edited, auditorium": lambda r: r["set"] == "rooms" and r["edits"] != "" and r["condition"].startswith("auditorium"),
    "edited, station": lambda r: r["set"] == "rooms" and r["edits"] != "" and r["condition"].startswith("station"),
    "unedited, originals and exports": lambda r: r["set"] == "originals" or r["condition"] == "export",
    "unedited, mixing": lambda r: r["set"] == "mixing",
    **{f"unedited, {room}": lambda r, room=room: r["set"] == "rooms" and r["condition"] == room for room in ROOMS},
}


def rates(rows: list[Row]) -> dict[str, tuple[float, float, float]]:
    """For each group: share flagged, share with exactly the right edits, rank score (nan for unedited files)."""
    unedited = np.array([float(r["score"]) for r in rows if is_unedited(r)])
    out = {}
    for name, belongs in GROUPS.items():
        group = [r for r in rows if belongs(r)]
        out[name] = (float(np.mean([r["found"] != "" for r in group])),
                     float(np.mean([set(r["found"].split("|")) == set(r["edits"].split("|")) for r in group])),
                     ranked_above(np.array([float(r["score"]) for r in group]), unedited) if group[0]["edits"] else float("nan"))
    return out


def accused_songs(rows: list[Row]) -> set[str]:
    return {r["song"] for r in rows if is_unedited(r) and r["found"]}


def main() -> None:
    table = []
    for version in sys.argv[1:]:
        names = sorted(p.stem for p in PREDICTIONS.glob(f"{version}_seed*.csv")) or [version]
        seeds = [read_predictions(name) for name in names]
        results = [rates(rows) for rows in seeds]
        for group in GROUPS:
            values = np.array([r[group] for r in results])
            table.append({"version": version, "seeds": len(seeds), "group": group}
                         | dict(zip(("flagged", "right_edits", "rank"), values.mean(axis=0).round(4), strict=True))
                         | {"flagged_lowest": values[:, 0].min().round(4), "flagged_highest": values[:, 0].max().round(4)})
        print(f"{version}: songs with a false alarm, for each seed: {[sorted(accused_songs(rows)) for rows in seeds]}")
    with (RESULTS / "development.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, table[0].keys())
        writer.writeheader()
        writer.writerows(table)
    for column in ("flagged", "right_edits", "rank"):
        print(f"\n{column:32s}" + "".join(f"{v:>18}" for v in sys.argv[1:]))
        for group in GROUPS:
            print(f"{group:32s}" + "".join(f"{r[column]:18.3f}" for r in table if r["group"] == group))


if __name__ == "__main__":
    main()
