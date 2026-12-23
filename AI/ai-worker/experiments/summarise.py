"""Turns the saved predictions into one row per method and condition.

Usage:  python -m experiments.summarise v1 v2_seed0 ...   (default: every saved prediction file)
"""

import csv
import math
import sys
from collections import defaultdict

import numpy as np
from sklearn.metrics import roc_auc_score

from experiments.paths import PREDICTIONS, RESULTS

Row = dict[str, str]
DETECTED = 0.9  # an edit counts as detectable when at least this share of files is flagged


def read_predictions(method: str) -> list[Row]:
    with (PREDICTIONS / f"{method}.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def wilson(hits: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95 % interval for a share. With 50 files the uncertainty is large, so it is always reported."""
    p, d = hits / n, 1 + z * z / n
    middle, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, middle - half), min(1.0, middle + half)


def summarise(method: str) -> list[dict[str, object]]:
    groups: dict[tuple[str, str], list[Row]] = defaultdict(list)
    for row in read_predictions(method):
        groups[row["set"], row["condition"]].append(row)
    clean = [float(r["score"]) for r in groups["originals", "original"]]
    out = []
    for (test_set, condition), rows in groups.items():
        flagged = sum(r["found"] != "" for r in rows)
        low, high = wilson(flagged, len(rows))
        truth = set(filter(None, rows[0]["edits"].split("|")))
        scores = [float(r["score"]) for r in rows]
        out.append({
            "method": method, "set": test_set, "condition": condition, "files": len(rows),
            "flagged": round(flagged / len(rows), 4), "low95": round(low, 4), "high95": round(high, 4),
            "right_edits": round(sum(set(filter(None, r["found"].split("|"))) == truth for r in rows) / len(rows), 4),
            "tempo_or_pitch": round(sum(any(e in r["found"] for e in ("time_stretch", "pitch_shift", "resample"))
                                        for r in rows) / len(rows), 4),
            "segments_flagged": round(sum(int(r["segments_flagged"]) for r in rows)
                                      / sum(int(r["segments"]) for r in rows), 4),
            "auc": round(float(roc_auc_score([0] * len(clean) + [1] * len(scores), clean + scores)), 4)
            if truth else "",
        })
    return out


def set_means(rows: list[dict[str, object]]) -> dict[str, dict[str, float]]:
    """Mean over the conditions of a test set. `tools` is also split by tool, unedited files are left out."""
    groups: dict[str, list[dict[str, object]]] = defaultdict(list)
    for r in rows:
        name = str(r["set"])
        if name == "indist" and r["condition"] == "original":
            continue
        groups[name].append(r)
        if name in ("tools", "combined"):
            groups[f"{name}: {str(r['condition']).split()[-1]}"].append(r)
    return {name: {k: float(np.mean([float(str(r[k])) for r in g])) for k in ("flagged", "right_edits", "segments_flagged")}
            for name, g in groups.items()}


def main() -> None:
    methods = sys.argv[1:] or sorted(p.stem for p in PREDICTIONS.glob("*.csv"))
    rows = []
    for method in methods:
        summary = summarise(method)
        rows += summary
        print(f"\n{method:24s} flagged  right edits  segments flagged")
        for name, m in set_means(summary).items():
            print(f"  {name:22s} {m['flagged']:6.1%} {m['right_edits']:9.1%} {m['segments_flagged']:12.1%}")
    if not sys.argv[1:]:
        with (RESULTS / "summary.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
