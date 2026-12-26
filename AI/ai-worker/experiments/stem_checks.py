"""Tests whether find_stem.py knows which stems are in a mix, on the version histories.

Usage:  python -m experiments.stem_checks path/to/musdb18

Every version is asked about its own song's stems and about the drums and vocals of another song. Versions with
a part pasted from another song are left out, because a foreign stem really is in there."""

import argparse
import json
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

import measures
from compare import SR
from experiments.compare_histories import STEMS, used_songs, write_csv
from experiments.histories import COUNTS
from experiments.paths import HISTORIES, RESULTS
from find_stem import NEEDED, find_stem

STRETCHED = {"tempo", "pitch"}


def read(path: Path) -> np.ndarray:
    return librosa.resample(sf.read(path, dtype="float32")[0], orig_sr=measures.SR, target_sr=SR)


def check_song(split: str, song: str, other: str) -> list[dict[str, object]]:
    folder = HISTORIES / split / song
    stems = {s: read(folder / f"stem-{s}.flac") for s in STEMS}
    stems |= {f"other song {s}": read(HISTORIES / split / other / f"stem-{s}.flac") for s in ("drums", "vocals")}
    inside: dict[str, set[str]] = {}
    past: dict[str, set[str]] = {}
    rows = []
    for v in json.loads((folder / "history.json").read_text(encoding="utf-8"))["versions"]:
        parent = v["parent"]
        inside[v["id"]] = set(inside[parent]) if parent else {"drums", "bass"}
        past[v["id"]] = (past[parent] if parent else set()) | {c["type"] for c in v["changes"]}
        for c in v["changes"]:
            if c["type"] == "stem_added":
                inside[v["id"]].add(c["stem"])
            if c["type"] == "stem_removed":
                inside[v["id"]].remove(c["stem"])
        if "part_replaced" in past[v["id"]]:
            continue
        mix = read(folder / f"{v['id']}.flac")
        group = "tempo or pitch changed" if past[v["id"]] & STRETCHED else "same tempo and pitch"
        rows += [{"split": split, "group": group, "inside": name in inside[v["id"]],
                  "strength": find_stem(mix, stem).strength} for name, stem in stems.items()]
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("musdb", type=Path)
    a = ap.parse_args()
    jobs = []
    for split in COUNTS:
        songs = used_songs(split, a.musdb)
        jobs += [(split, song, songs[(i + 1) % len(songs)]) for i, song in enumerate(songs)]
    with ProcessPoolExecutor(6) as pool:
        rows = [r for part in pool.map(check_song, *zip(*jobs, strict=True)) for r in part]
    groups = defaultdict(list)
    for r in rows:
        groups[r["split"], r["group"], r["inside"]].append(r["strength"])
    summary = [{"split": split, "group": group, "stem_is_inside": inside, "questions": len(v),
                "said_yes": round(float(np.mean(np.array(v) > NEEDED)), 4), "lowest": min(v),
                "median": round(float(np.median(v)), 1), "highest": max(v)} for (split, group, inside), v in groups.items()]
    write_csv(RESULTS / "history_stem_checks.csv", summary)
    print(*summary, sep="\n")


if __name__ == "__main__":
    main()
