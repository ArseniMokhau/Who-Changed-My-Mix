"""A2: is the place of a cut or a replaced part right?

Usage:  python -m article.places [--trial]

The first test saved only the lengths, so the existing pairs of versions are lined up again. The names are those the
program gives for the saved clues. `--trial` takes two songs and writes nothing."""

import argparse
import json
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

import measures
from article.common import RESULTS, drawn_again, percentile_90
from classify import named_changes
from compare import SR, compare_aligned
from experiments.compare_histories import CLUES, comparable, write_csv
from experiments.extra_pairs import FULL_MIX, used
from experiments.paths import HISTORIES, JOBS
from experiments.several_changes import far_apart, net_changes

KINDS = ("cut", "part_replaced")
WITHIN = (0.1, 0.5, 1.0)  # seconds
Span = tuple[float, float]


def moved(time: float, later: Sequence[dict]) -> float:
    """Where a moment ends up after the later changes, in seconds of the last version."""
    for c in later:
        if c["type"] == "tempo":
            time /= c["amount"]
        elif c["type"] == "cut" and time > c["start"]:
            time = max(c["start"], time - c["amount"])
    return time


def overlap(true: Span, found: Sequence[Span]) -> float:
    """The time both have in common, divided by the time that at least one of them covers."""
    shared = sum(max(0.0, min(true[1], b) - max(true[0], a)) for a, b in found)
    return shared / (true[1] - true[0] + sum(b - a for a, b in found) - shared)


def place(kind: str, regions: dict[str, list[dict]]) -> tuple[float | None, int]:
    """The start of the longest cut or different part in a report, and how many there are."""
    if kind == "cut":
        longest = max(regions["cuts"], key=lambda c: abs(c["missing"]), default=None)
        return (longest["at"] if longest else None), len(regions["cuts"])
    span = max(regions["different"], key=lambda s: s["end"] - s["start"], default=None)
    return (span["start"] if span else None), len(regions["different"])


def place_row(kind: str, true: Span, regions: dict[str, list[dict]]) -> dict[str, object]:
    start, places = place(kind, regions)
    return {"true_start": round(true[0], 3), "true_end": round(true[1], 3), "places": places,
            "start": "" if start is None else start,
            "start_error": "" if start is None else round(abs(start - true[0]), 3),
            "overlap": round(overlap(true, [(s["start"], s["end"]) for s in regions["different"]]), 3) if kind == "part_replaced" else ""}


def pairs_of(split: str, song: str) -> list[tuple[str, Path, str, str, str, list[dict]]]:
    """Group, folder, name, old version, new version and true changes of all pairs of one song."""
    def versions(folder: Path) -> list[dict]:
        return json.loads((folder / "history.json").read_text(encoding="utf-8"))["versions"]

    chain, mixed = HISTORIES / split / song, HISTORIES / f"{split}-mixed" / song
    pairs = [("single steps", chain, v["id"], v["parent"], v["id"], v["changes"]) for v in versions(chain) if v["parent"]]
    pairs += [("several steps", chain, f"{a}-{b}", a, b, net_changes(versions(chain), a, b)) for a, b in far_apart()]
    return pairs + [("mixtures", mixed, v["id"], FULL_MIX, v["id"], v["changes"]) for v in versions(mixed) if v["parent"]]


def measure_song(split: str, song: str) -> list[dict[str, object]]:
    endings = {"single steps": "", "several steps": "-steps", "mixtures": "-mixed"}
    saved = {(g, p["version"]): p for g, end in endings.items()
             for p in json.loads((CLUES / f"{split}{end}__{song}.json").read_text(encoding="utf-8"))}
    sounds: dict[Path, np.ndarray] = {}

    def sound(path: Path) -> np.ndarray:
        if path not in sounds:
            sounds[path] = librosa.resample(sf.read(path, dtype="float32")[0], orig_sr=measures.SR, target_sr=SR)
        return sounds[path]

    rows = []
    for group, folder, name, old, new, true in pairs_of(split, song):
        here = [i for i, c in enumerate(true) if c["type"] in KINDS]
        if len(here) != 1:
            continue
        c, later, pair = true[here[0]], true[here[0] + 1:], saved[group, name]
        comparison, _ = compare_aligned(sound(folder / f"{old}.flac"), sound(folder / f"{new}.flac"))
        longest = max((x.missing for x in comparison.cuts), key=abs, default=None)
        if pair["measured"]["cut"] != longest:
            raise RuntimeError(f"{song} {name}: lined up differently from the first test.")
        names = {kind for kind, _, _ in named_changes(pair["with_stems"], pair["stems"])} if comparable(pair) else set()
        regions = {"cuts": [asdict(x) for x in comparison.cuts], "different": [{"start": a, "end": b} for a, b in comparison.different]}
        rows.append({"group": group, "split": split, "song": song, "version": name, "type": c["type"], "length": c["amount"],
                     "named": c["type"] in names,
                     **place_row(c["type"], (moved(c["start"], later), moved(c["end"], later)), regions)})
    return rows


def summary(rows: list[dict[str, object]]) -> dict[str, object]:
    """Missed changes and changes without a place count as not within any distance of the true start."""
    placed = [r for r in rows if r["named"] and r["start"] != ""]
    songs, all_songs = [str(r["song"]) for r in placed], [str(r["song"]) for r in rows]
    out: dict[str, object] = {"songs": len(set(all_songs)), "pairs": len(rows), "missed": sum(not r["named"] for r in rows),
                              "named_without_place": sum(bool(r["named"]) and r["start"] == "" for r in rows), "with_place": len(placed)}

    def add(name: str, values: tuple[float, float, float] | tuple[str, str, str]) -> None:
        out.update({name: values[0], f"{name}_low95": values[1], f"{name}_high95": values[2]})

    empty = ("", "", "")
    errors = [float(r["start_error"]) for r in placed]
    add("start_error_median", drawn_again(errors, songs, np.median) if placed else empty)
    add("start_error_90_percent", drawn_again(errors, songs, percentile_90) if placed else empty)
    for limit in WITHIN:
        add(f"within_{limit}s_of_placed", drawn_again([e <= limit for e in errors], songs) if placed else empty)
        add(f"within_{limit}s_of_all", drawn_again(
            [bool(r["named"]) and r["start"] != "" and float(r["start_error"]) <= limit for r in rows], all_songs))
    shared = [(float(r["overlap"]), str(r["song"])) for r in placed if r["overlap"] != ""]
    add("overlap_median", drawn_again(*zip(*shared, strict=True), np.median) if shared else empty)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trial", action="store_true")
    trial = ap.parse_args().trial
    songs = [(split, song) for split in ("check", "final") for song in used(split)[:1 if trial else None]]
    with ProcessPoolExecutor(min(JOBS, 6)) as pool:
        rows = [r for part in pool.map(measure_song, *zip(*songs, strict=True)) for r in part]
    groups = [(kind, group) for kind in KINDS for group in dict.fromkeys(r["group"] for r in rows)]
    table = [{"type": kind, "group": group, **summary([r for r in rows if (r["type"], r["group"]) == (kind, group)])}
             for kind, group in groups if any((r["type"], r["group"]) == (kind, group) for r in rows)]
    if not trial:
        write_csv(RESULTS / "place_pairs.csv", rows)
        write_csv(RESULTS / "place_summary.csv", table)
    for row in table:
        print(row)


if __name__ == "__main__":
    main()
