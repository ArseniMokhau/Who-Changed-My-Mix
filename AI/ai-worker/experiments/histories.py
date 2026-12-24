"""Makes version histories with known changes from the MUSDB18 stems.

Usage:  python -m experiments.histories path/to/musdb18 [--split tune check]

Every song gets a chain, as in a real production (draft, more stems, balance, effect, master, edit), and
branches with exactly one change to the full mix. `history.json` in the song's folder lists the true
changes of every step. The effects of `tune` are made with pedalboard, those of `check` with SoX, so a
rule that only fits one tool is noticed. `final` stays closed until the methods are settled."""

import argparse
import io
import json
import random
import subprocess
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import pedalboard
import soundfile as sf

from edits import HELD_OUT_TOOL, SOURCE_SR, change_speed, encode_mp3, pitch_shift, sox, time_stretch
from experiments.paths import HISTORIES, JOBS

SEED = 0
EXCERPT_SEC = 40
STEMS = ("drums", "bass", "other", "vocals")  # streams 1 to 4 of a MUSDB18 file; it has no separate guitar
SILENT_DB = -30  # a stem this far below the mix cannot be heard, so the song is left out
SILENCE_DB = -70
PEAK = 0.25  # leaves room for the louder versions
TOOLS = {"tune": "pedalboard", "check": HELD_OUT_TOOL, "final": HELD_OUT_TOOL}
COUNTS = {"tune": 20, "check": 20}  # songs; `final` gets the other test songs
SCOPES = {"cut": "edit", "part_replaced": "edit", "tempo": "edit", "pitch": "edit", "stem_added": "mix",
          "stem_removed": "mix", "stem_gain": "mix", "stem_eq": "mix", "stem_reverb": "mix", "gain": "master",
          "eq": "master", "compression": "master", "reverb": "master"}


@dataclass(frozen=True)
class Change:
    """One true change. Times are seconds in the new version."""

    type: str
    amount: float | str | None = None
    stem: str | None = None
    start: float | None = None
    end: float | None = None

    @property
    def scope(self) -> str:
        return SCOPES[self.type]


@dataclass
class Entry:
    id: str
    parent: str | None
    changes: list[Change] = field(default_factory=list)


def read_stems(path: Path) -> dict[str, np.ndarray]:
    def stream(i: int) -> np.ndarray:
        wav = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-map", f"0:a:{i}", "-ac", "1",
                              "-ar", str(SOURCE_SR), "-f", "wav", "-"], capture_output=True, check=True).stdout
        return sf.read(io.BytesIO(wav), dtype="float32")[0]

    return {name: stream(i) for i, name in enumerate(STEMS, 1)}


def level_db(y: np.ndarray) -> float:
    return float(20 * np.log10(np.sqrt(np.mean(y.astype(np.float64) ** 2)) + 1e-9))


def busiest_part(stems: dict[str, np.ndarray]) -> dict[str, np.ndarray] | None:
    """The excerpt in which the quietest stem is loudest, or None when a stem is missing everywhere."""
    n = EXCERPT_SEC * SOURCE_SR
    length = min(len(y) for y in stems.values())
    if length < n:
        return None

    def quietest(start: int) -> float:
        parts = [y[start:start + n] for y in stems.values()]
        together = level_db(np.sum(parts, axis=0))
        return min(level_db(p) for p in parts) - together if together > SILENCE_DB else -np.inf

    start = max(range(0, length - n + 1, 5 * SOURCE_SR), key=quietest)
    if quietest(start) < SILENT_DB:
        return None
    parts = {name: y[start:start + n] for name, y in stems.items()}
    scale = PEAK / np.abs(sum(parts.values())).max()
    return {name: y * scale for name, y in parts.items()}


def equalise(y: np.ndarray, tool: str, kind: str, db: float) -> np.ndarray:
    if tool == HELD_OUT_TOOL:
        effect = {"bass": ("bass", str(db), "150"), "treble": ("treble", str(db), "5000"),
                  "mid": ("equalizer", "1500", "1.0q", str(db))}[kind]
        return sox(y, SOURCE_SR, *effect)
    plugin = {"bass": pedalboard.LowShelfFilter(150, db), "treble": pedalboard.HighShelfFilter(5000, db),
              "mid": pedalboard.PeakFilter(1500, db, 1.0)}[kind]
    return pedalboard.Pedalboard([plugin])(y, SOURCE_SR)


def compress(y: np.ndarray, tool: str, depth_db: float, ratio: float) -> np.ndarray:
    """The threshold lies `depth_db` below the loudest moments, so quiet songs are compressed too."""
    peak = 20 * np.log10(np.abs(y).max() + 1e-9)
    threshold = peak - depth_db
    if tool == HELD_OUT_TOOL:
        points = f"6:-90,-90,{threshold:.2f},{threshold:.2f},0,{threshold - threshold / ratio:.2f}"
        out = sox(y, SOURCE_SR, "compand", "0.005,0.1", points, headroom=1.0)
    else:
        out = pedalboard.Pedalboard([pedalboard.Compressor(threshold, ratio, 5, 100)])(y, SOURCE_SR)
    return out * 10 ** ((level_db(y) - level_db(out)) / 20)  # as loud as before; a volume change is its own entry


def reverberate(y: np.ndarray, tool: str, room: float) -> np.ndarray:
    if tool == HELD_OUT_TOOL:
        return sox(y, SOURCE_SR, "reverb", "50", "50", str(round(100 * room)))[:len(y)]
    return pedalboard.Pedalboard([pedalboard.Reverb(room, wet_level=0.33, dry_level=0.5)])(y, SOURCE_SR)


def crossfaded(parts: list[np.ndarray], fade_sec: float = 0.01) -> np.ndarray:
    """Joins the parts with short fades, as every editor does to avoid clicks."""
    n = int(fade_sec * SOURCE_SR)
    ramp = np.linspace(0, 1, n, dtype=np.float32)
    out = parts[0]
    for part in parts[1:]:
        middle = out[-n:] * (1 - ramp) + part[:n] * ramp
        out = np.concatenate([out[:-n], middle, part[n:]])
    return out


class Workshop:
    """Makes one random change after another. The same song always gets the same changes."""

    def __init__(self, stems: dict[str, np.ndarray], other_song: np.ndarray, rng: random.Random, tool: str) -> None:
        self.stems, self.other_song, self.rng, self.tool = stems, other_song, rng, tool

    def signed(self, low: float, high: float) -> float:
        return round(self.rng.choice((-1, 1)) * self.rng.uniform(low, high), 1)

    def mix_of(self, changed: dict[str, np.ndarray]) -> np.ndarray:
        return sum({**self.stems, **changed}.values())

    def stem_gain(self) -> tuple[dict[str, np.ndarray], Change]:
        stem, db = self.rng.choice(STEMS), self.signed(2, 6)
        return {stem: self.stems[stem] * 10 ** (db / 20)}, Change("stem_gain", db, stem)

    def stem_reverb(self) -> tuple[dict[str, np.ndarray], Change]:
        stem, room = self.rng.choice(("drums", "other", "vocals")), round(self.rng.uniform(0.4, 0.9), 2)
        return {stem: reverberate(self.stems[stem], self.tool, room)}, Change("stem_reverb", room, stem)

    def stem_eq(self) -> tuple[dict[str, np.ndarray], Change]:
        stem, kind, db = self.rng.choice(STEMS), self.rng.choice(("bass", "mid", "treble")), self.signed(4, 9)
        if stem == "bass":
            kind = "bass"  # it has hardly any treble to change
        return {stem: equalise(self.stems[stem], self.tool, kind, db)}, Change("stem_eq", f"{kind} {db:+}", stem)

    def stem_removed(self) -> tuple[dict[str, np.ndarray], Change]:
        stem = self.rng.choice(STEMS)
        return {stem: np.zeros_like(self.stems[stem])}, Change("stem_removed", stem=stem)

    def eq(self, y: np.ndarray) -> tuple[np.ndarray, Change]:
        kind, db = self.rng.choice(("bass", "mid", "treble")), self.signed(2, 6)
        return equalise(y, self.tool, kind, db), Change("eq", f"{kind} {db:+}")

    def compression(self, y: np.ndarray) -> tuple[np.ndarray, Change]:
        depth, ratio = round(self.rng.uniform(12, 24), 1), round(self.rng.uniform(2, 5), 1)
        return compress(y, self.tool, depth, ratio), Change("compression", f"{depth} dB {ratio}:1")

    def gain(self, y: np.ndarray, db: float | None = None) -> tuple[np.ndarray, Change]:
        db = self.signed(1, 6) if db is None else db
        return y * 10 ** (db / 20), Change("gain", db)

    def reverb(self, y: np.ndarray) -> tuple[np.ndarray, Change]:
        room = round(self.rng.uniform(0.4, 0.9), 2)
        return reverberate(y, self.tool, room), Change("reverb", room)

    def cut(self, y: np.ndarray) -> tuple[np.ndarray, Change]:
        length = round(self.rng.uniform(2, 8), 1)
        start = round(self.rng.uniform(6, len(y) / SOURCE_SR - length - 6), 1)
        a, b = int(start * SOURCE_SR), int((start + length) * SOURCE_SR)
        return crossfaded([y[:a], y[b:]]), Change("cut", length, start=start, end=start)

    def replaced(self, y: np.ndarray) -> tuple[np.ndarray, Change]:
        length = round(self.rng.uniform(3, 8), 1)
        start = round(self.rng.uniform(4, len(y) / SOURCE_SR - length - 4), 1)
        a, b = int(start * SOURCE_SR), int((start + length) * SOURCE_SR)
        other = self.other_song[a:b]
        louder = 10 ** ((level_db(y) - level_db(other)) / 20)
        louder = min(louder, 0.9 / float(np.abs(other).max() + 1e-9))  # must not clip
        return (crossfaded([y[:a], other * louder, y[b:]])[:len(y)],
                Change("part_replaced", length, start=start, end=round(start + length, 1)))

    def tempo(self, y: np.ndarray) -> tuple[np.ndarray, Change]:
        ratio = round(1 + self.signed(2, 20) / 100, 3)
        return time_stretch(y, SOURCE_SR, ratio, self.tool), Change("tempo", ratio)

    def pitch(self, y: np.ndarray) -> tuple[np.ndarray, Change]:
        semitones = self.rng.choice((-4, -3, -2, -1, 1, 2, 3, 4))
        return pitch_shift(y, SOURCE_SR, semitones, self.tool), Change("pitch", semitones)

    def speed(self, y: np.ndarray) -> tuple[np.ndarray, list[Change]]:
        ratio = round(1 + self.signed(2, 12) / 100, 3)
        faster = change_speed(y, SOURCE_SR, ratio, self.tool if self.tool == HELD_OUT_TOOL else "librosa")
        return faster, [Change("tempo", ratio), Change("pitch", round(12 * float(np.log2(ratio)), 2))]


def make_history(stems: dict[str, np.ndarray], other_song: np.ndarray, name: str,
                 tool: str) -> list[tuple[Entry, np.ndarray]]:
    rng = random.Random(f"{SEED}:{name}")
    full = sum(stems.values())
    make = Workshop(stems, other_song, rng, tool)

    versions: list[tuple[Entry, np.ndarray]] = []

    def add(name: str, parent: str | None, y: np.ndarray, changes: list[Change]) -> np.ndarray:
        versions.append((Entry(name, parent, changes), y.astype(np.float32)))
        return y

    # the chain
    third, fourth = rng.sample(("other", "vocals"), 2)
    draft = add("v1", None, stems["drums"] + stems["bass"], [])
    more = add("v2", "v1", draft + stems[third], [Change("stem_added", stem=third)])
    add("v3", "v2", more + stems[fourth], [Change("stem_added", stem=fourth)])
    balanced, change = make.stem_gain()
    add("v4", "v3", make.mix_of(balanced), [change])
    effect, change = rng.choice((make.stem_reverb, make.stem_eq))()
    # the effect goes on the stem as it was before v4, so its new loudness has to be put on again
    louder = {s: 10 ** ((level_db(y) - level_db(stems[s])) / 20) for s, y in balanced.items()}
    v5 = add("v5", "v4", make.mix_of({**balanced, **{s: y * louder.get(s, 1.0) for s, y in effect.items()}}), [change])
    y, eq_change = make.eq(v5)
    y, compression_change = make.compression(y)
    y, gain_change = make.gain(y, round(rng.uniform(2, 6), 1))
    v6 = add("v6", "v5", y, [eq_change, compression_change, gain_change])
    y, change = rng.choice((make.cut, make.replaced))(v6)
    v7 = add("v7", "v6", y, [change])
    y, change = rng.choice((make.tempo, make.pitch))(v7)
    add("v8", "v7", y, [change])

    # one change each to the full mix
    for kind, draw in (("gain", make.stem_gain), ("reverb", make.stem_reverb), ("eq", make.stem_eq)):
        changed, change = draw()
        add(f"v3-stem-{kind}", "v3", make.mix_of(changed), [change])
    changed, change = make.stem_removed()
    add("v3-stem-removed", "v3", make.mix_of(changed), [change])
    whole: dict[str, Callable[[np.ndarray], tuple[np.ndarray, Change]]] = {
        "gain": make.gain, "eq": make.eq, "compression": make.compression, "reverb": make.reverb, "cut": make.cut,
        "replaced": make.replaced, "tempo": make.tempo, "pitch": make.pitch}
    for kind, edit in whole.items():
        y, change = edit(full)
        add(f"v3-{kind}", "v3", y, [change])
    y, changes = make.speed(full)
    add("v3-speed", "v3", y, changes)
    add("v3-mp3", "v3", encode_mp3(full, SOURCE_SR, rng.choice((128, 192, 256)))[:len(full)], [])
    add("v3-same", "v3", full, [])
    return versions


def write_song(source: Path, other: Path, out: Path, tool: str) -> bool:
    """False when the song has a silent stem."""
    if (out / "history.json").exists():
        return True
    stems = busiest_part(read_stems(source))
    if stems is None:
        return False
    foreign = busiest_part(read_stems(other)) or stems
    other_song = sum(foreign.values()) if foreign is not stems else sum(stems.values())[::-1]
    out.mkdir(parents=True, exist_ok=True)
    for name, y in stems.items():
        sf.write(out / f"stem-{name}.flac", y, SOURCE_SR, subtype="PCM_24")
    entries = []
    for entry, y in make_history(stems, other_song, out.name, tool):
        peak = float(np.abs(y).max())
        if peak > 1:
            raise ValueError(f"{out.name} {entry.id} clips at {peak:.2f}.")
        sf.write(out / f"{entry.id}.flac", y, SOURCE_SR, subtype="PCM_24")
        entries.append({"id": entry.id, "parent": entry.parent,
                        "changes": [{**asdict(c), "scope": c.scope} for c in entry.changes]})
    (out / "history.json").write_text(json.dumps(
        {"song": out.name, "tool": tool, "seconds": EXCERPT_SEC, "versions": entries}, indent=1), encoding="utf-8")
    return True


def songs_of(split: str, musdb: Path) -> list[Path]:
    """Candidates in a fixed random order. `check` and `final` share the test songs, never a song."""
    songs = sorted((musdb / ("train" if split == "tune" else "test")).glob("*.stem.mp4"))
    random.Random(SEED).shuffle(songs)
    if split == "tune":
        return songs
    return songs[:25] if split == "check" else songs[25:]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("musdb", type=Path)
    ap.add_argument("--split", nargs="+", choices=tuple(TOOLS), default=["tune", "check"])
    a = ap.parse_args()
    for split in a.split:
        songs = songs_of(split, a.musdb)
        limit = COUNTS.get(split, len(songs))
        songs = songs[:limit + 5]  # a few spare ones for songs with a silent stem
        with ProcessPoolExecutor(min(JOBS, 4)) as pool:
            jobs = [pool.submit(write_song, s, songs[(i + 1) % len(songs)],
                                HISTORIES / split / s.name.removesuffix(".stem.mp4"), TOOLS[split])
                    for i, s in enumerate(songs)]  # few processes: each holds whole songs
            made = [s.name for s, job in zip(songs, jobs, strict=True) if job.result()]
        print(f"{split}: {len(made)} of {len(songs)} songs, the first {min(limit, len(made))} are used")


if __name__ == "__main__":
    main()
