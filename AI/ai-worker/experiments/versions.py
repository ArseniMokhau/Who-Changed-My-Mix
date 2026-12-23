"""Compares v1, the first v2 (with a reverb answer) and v2: was a speed or pitch edit reported?

Usage:  python -m experiments.versions
"""

import csv
from collections import defaultdict

import numpy as np

from experiments.figures import runs
from experiments.paths import RESULTS
from experiments.summarise import read_predictions
from model import EDITS

METHODS = ("v1", "v2first", "v2")


def groups(row: dict[str, str]) -> list[str]:
    """The lines of the table a test file belongs to."""
    test_set, condition = row["set"], row["condition"]
    tool = condition.split()[-1]
    if test_set == "rooms":
        room = condition.split()[0]
        if row["edits"]:
            return [f"edited in the {room}", f"edited in the {room}: {tool}"]
        return [f"unedited, {condition}"]
    if test_set == "mixing":
        return ["unedited, reverb 0.3 and 0.7" if condition.startswith("reverb") else "unedited, volume, EQ or compression"]
    if test_set == "originals":
        return ["unedited or MP3"]
    if test_set in ("tools", "combined"):
        return [test_set, f"{test_set}: {tool}"]
    return [test_set] if row["edits"] else []


def main() -> None:
    table: dict[str, dict[str, object]] = defaultdict(dict)
    for method in METHODS:
        values: dict[str, list[float]] = defaultdict(list)
        for run in runs(method):
            flagged: dict[str, list[bool]] = defaultdict(list)
            for row in read_predictions(run):
                for name in groups(row):
                    flagged[name].append(bool(set(row["found"].split("|")) & set(EDITS)))
            for name, hits in flagged.items():
                values[name].append(float(np.mean(hits)))
                table[name] |= {"group": name, "files": len(hits)}
        for name, v in values.items():
            table[name] |= {method: round(float(np.mean(v)), 4), f"{method}_low": round(min(v), 4), f"{method}_high": round(max(v), 4)}
    rows = sorted(table.values(), key=lambda r: str(r["group"]))
    with (RESULTS / "versions.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    for r in rows:
        print(f"{r['group']!s:42s}{r['files']:5d}" + "".join(
            f" | {m} {r[m]:6.1%} ({r[f'{m}_low']:.1%} to {r[f'{m}_high']:.1%})" for m in METHODS))


if __name__ == "__main__":
    main()
