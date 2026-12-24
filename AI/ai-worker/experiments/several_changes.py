"""Pairs of versions with several changes between them, made in two ways.

Usage:  python -m experiments.several_changes make|separate|measure [--split tune check]

steps     two versions of a chain that are not neighbours, such as v1 and v8. Nothing new is made for them.
mixtures  2 to 5 random changes to the full mix at once, in {split}-mixed/. In the chains the same changes always come
          together, in the same order; here they do not.

make      writes the mixtures from the stems that histories.py has saved
separate  splits the mixtures into stems (graphics card, about 20 s per song)
measure   lines up both kinds with their parents and saves the clues, exactly as for the histories"""

import argparse
import json
import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from itertools import combinations, pairwise

import numpy as np
import soundfile as sf

from edits import SOURCE_SR
from experiments.compare_histories import measure_pairs, measure_song, separate_song
from experiments.extra_pairs import FULL_MIX, used
from experiments.histories import SEED, STEMS, TOOLS, Change, Workshop
from experiments.paths import HISTORIES, JOBS

CHAIN = ("v1", "v2", "v3", "v4", "v5", "v6", "v7", "v8")
SIZES = (2, 2, 3, 3, 4, 4, 5, 5)  # changes per mixture
TRIES = 200
# in the order of a real production: first the stems, then the whole mix, then the edits
ORDER = ("stem_removed", "stem_gain", "stem_eq", "stem_reverb", "eq", "compression", "reverb", "gain", "cut", "part_replaced",
         "tempo", "pitch")


def net_changes(versions: list[dict], old: str, new: str) -> list[dict]:
    """The true changes between two versions of a chain. Whatever was done to a stem that the old version does not
    have is part of adding it."""
    names = [v["id"] for v in versions]
    steps = [c for v in versions[names.index(old) + 1:names.index(new) + 1] for c in v["changes"]]
    added = {c["stem"] for c in steps if c["type"] == "stem_added"}
    return [c for c in steps if c["type"] == "stem_added" or c["stem"] is None or c["stem"] not in added]


def far_apart() -> list[tuple[str, str]]:
    return [pair for pair in combinations(CHAIN, 2) if pair not in set(pairwise(CHAIN))]


def draw_types(rng: random.Random, size: int) -> list[str]:
    """Never a cut and a replaced part together: they would be hard to tell apart in the list of true changes."""
    while True:
        types = rng.sample(ORDER, size)
        if not {"cut", "part_replaced"} <= set(types):
            return sorted(types, key=ORDER.index)


def mixture(make: Workshop, types: list[str]) -> tuple[np.ndarray, list[Change]] | None:
    """None when two changes fall on the same stem, or when the result clips."""
    changed: dict[str, np.ndarray] = {}
    changes = []
    for kind in (t for t in types if t.startswith("stem_")):
        stem, change = getattr(make, kind)()
        if stem.keys() & changed.keys():
            return None
        changed |= stem
        changes.append(change)
    y = make.mix_of(changed)
    for kind in (t for t in types if not t.startswith("stem_")):
        y, change = getattr(make, "replaced" if kind == "part_replaced" else kind)(y)
        changes.append(change)
    return (y, changes) if np.abs(y).max() <= 1 else None


def make_song(split: str, song: str, other: str) -> None:
    out = HISTORIES / f"{split}-mixed" / song
    if (out / "history.json").exists():
        return
    out.mkdir(parents=True, exist_ok=True)

    def read(folder: str, name: str) -> np.ndarray:
        return sf.read(HISTORIES / split / folder / f"{name}.flac", dtype="float32")[0]

    rng = random.Random(f"{SEED}:mixed:{song}")
    make = Workshop({s: read(song, f"stem-{s}") for s in STEMS}, read(other, FULL_MIX), rng, TOOLS[split])
    sf.write(out / f"{FULL_MIX}.flac", read(song, FULL_MIX), SOURCE_SR, subtype="PCM_24")
    versions = [{"id": FULL_MIX, "parent": None, "changes": []}]
    for i, size in enumerate(SIZES):
        made = next(m for _ in range(TRIES) if (m := mixture(make, draw_types(rng, size))))
        name = f"mixed-{i}"
        sf.write(out / f"{name}.flac", made[0], SOURCE_SR, subtype="PCM_24")
        versions.append({"id": name, "parent": FULL_MIX, "changes": [{**asdict(c), "scope": c.scope} for c in made[1]]})
    (out / "history.json").write_text(json.dumps({"song": song, "versions": versions}, indent=1), encoding="utf-8")


def measure_steps(split: str, song: str) -> None:
    """The pairs are saved as {split}-steps, with both versions in the name: v1-v8."""
    versions = json.loads((HISTORIES / split / song / "history.json").read_text(encoding="utf-8"))["versions"]
    wanted = [(f"{old}-{new}", old, new, net_changes(versions, old, new)) for old, new in far_apart()]
    measure_pairs(f"{split}-steps", song, HISTORIES / split / song, split, wanted)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("make", "separate", "measure"))
    ap.add_argument("--split", nargs="+", choices=tuple(TOOLS), default=["tune", "check"])
    a = ap.parse_args()
    songs = {split: used(split) for split in a.split}
    if a.step == "separate":
        for split, names in songs.items():
            for song in names:
                separate_song(f"{split}-mixed", song)
                print(split, song, flush=True)
        return
    with ProcessPoolExecutor(min(JOBS, 6)) as pool:
        jobs = []
        for split, names in songs.items():
            for i, song in enumerate(names):
                if a.step == "make":
                    jobs.append(pool.submit(make_song, split, song, names[(i + 1) % len(names)]))
                else:
                    jobs += [pool.submit(measure_song, f"{split}-mixed", song), pool.submit(measure_steps, split, song)]
        for job in jobs:
            job.result()


if __name__ == "__main__":
    main()
