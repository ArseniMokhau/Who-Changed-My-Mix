"""Makes the pairs the version histories lack: harmless copies, and changes that no approach has a name for.

Usage:  python -m experiments.extra_pairs make|separate|measure [--split tune check]

make      writes the versions next to the histories, in {split}-extra/ (only from the full mix, v3)
separate  splits them into stems (graphics card)
measure   lines them up with the full mix and saves the clues, exactly as for the histories

A harmless copy sounds the same: another file format, sample rate or bit depth. The formats of the check songs
have other settings than those of the tuning songs, and Opus is only there. The unknown changes are not made for
the tuning songs, so nothing can be fitted to them. The final songs also get weaker ones."""

import argparse
import json
import subprocess
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from functools import partial

import numpy as np
import soundfile as sf

from edits import HEADROOM, SOURCE_SR, resample, sox
from experiments.compare_histories import LEVELS, measure_song, separate_song
from experiments.histories import level_db
from experiments.paths import HISTORIES, JOBS

FULL_MIX = "v3"
FADE_SEC = 10
HISS_DB = -35  # against the mix
CODECS = {"mp3": ("libmp3lame", "mp3"), "aac": ("aac", "adts"), "vorbis": ("libvorbis", "ogg"), "opus": ("libopus", "ogg")}
Edit = Callable[[np.ndarray], np.ndarray]


def recode(codec: str, kbps: int, y: np.ndarray) -> np.ndarray:
    """There and back through a lossy format. A delay that the format adds stays, as in a real file."""
    encoder, container = CODECS[codec]
    raw = ["-f", "f32le", "-ar", str(SOURCE_SR), "-ac", "1"]
    small = subprocess.run(["ffmpeg", "-loglevel", "error", *raw, "-i", "-", "-codec:a", encoder, "-b:a", f"{kbps}k",
                            "-f", container, "-"], input=(y * HEADROOM).astype(np.float32).tobytes(), capture_output=True, check=True)
    back = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", {"adts": "aac"}.get(container, container), "-i", "-", *raw, "-"],
                          input=small.stdout, capture_output=True, check=True)
    return np.frombuffer(back.stdout, dtype=np.float32) / HEADROOM


def other_rate(rate: int, tool: str, y: np.ndarray) -> np.ndarray:
    return resample(resample(y, SOURCE_SR, rate, tool), rate, SOURCE_SR, tool)


def sixteen_bit(y: np.ndarray) -> np.ndarray:
    rng = np.random.default_rng(0)
    dither = rng.random(len(y)) - rng.random(len(y))
    return np.round(y * 32767 + dither) / 32767


def as_loud(edit: Edit, y: np.ndarray) -> np.ndarray:
    """The change without the change of volume that comes with it, which has a name of its own."""
    out = edit(y)[:len(y)]
    return out * 10 ** ((level_db(y) - level_db(out)) / 20)


def hiss(y: np.ndarray, db: float = HISS_DB) -> np.ndarray:
    noise = np.random.default_rng(0).standard_normal(len(y))
    return y + noise * 10 ** ((level_db(y) + db) / 20)


def fade_out(y: np.ndarray, seconds: int = FADE_SEC) -> np.ndarray:
    n = seconds * SOURCE_SR
    return np.concatenate([y[:-n], y[-n:] * np.linspace(1, 0, n)])


def _sox(*effect: str) -> Edit:
    return lambda y: sox(y, SOURCE_SR, *effect)


HARMLESS: dict[str, dict[str, Edit]] = {
    "tune": {"mp3-96": partial(recode, "mp3", 96), "mp3-320": partial(recode, "mp3", 320), "aac-128": partial(recode, "aac", 128),
             "vorbis-128": partial(recode, "vorbis", 128), "48-khz": partial(other_rate, 48000, "librosa"), "16-bit": sixteen_bit},
    "check": {"mp3-112": partial(recode, "mp3", 112), "mp3-224": partial(recode, "mp3", 224), "aac-160": partial(recode, "aac", 160),
              "opus-96": partial(recode, "opus", 96), "48-khz": partial(other_rate, 48000, "ffmpeg"), "16-bit": sixteen_bit}}
HARMLESS["final"] = HARMLESS["check"]
UNKNOWN: dict[str, Edit] = {
    "saturation": partial(as_loud, _sox("overdrive", "10", "10")), "hiss": hiss,
    "chorus": partial(as_loud, _sox("chorus", "0.7", "0.9", "55", "0.4", "0.25", "2", "-t")),
    "tremolo": partial(as_loud, _sox("tremolo", "5", "40")), "fade-out": fade_out}
WEAK: dict[str, Edit] = {
    "weak-saturation": partial(as_loud, _sox("overdrive", "3", "10")), "weak-hiss": partial(hiss, db=HISS_DB - 15),
    "weak-tremolo": partial(as_loud, _sox("tremolo", "5", "10")), "weak-fade-out": partial(fade_out, seconds=3)}


def used(split: str) -> list[str]:
    """The songs the histories were scored on."""
    return [f.stem.split("__", 1)[1] for f in sorted(LEVELS.glob(f"{split}__*.npz"))]


def make_song(split: str, song: str) -> None:
    out = HISTORIES / f"{split}-extra" / song
    if (out / "history.json").exists():
        return
    out.mkdir(parents=True, exist_ok=True)
    full = sf.read(HISTORIES / split / song / f"{FULL_MIX}.flac", dtype="float32")[0]
    edits = {f"harmless-{n}": e for n, e in HARMLESS[split].items()}
    if split != "tune":
        edits |= {f"unknown-{n}": e for n, e in (UNKNOWN | (WEAK if split == "final" else {})).items()}
    versions = [{"id": FULL_MIX, "parent": None, "changes": []}]
    sf.write(out / f"{FULL_MIX}.flac", full, SOURCE_SR, subtype="PCM_24")
    for name, edit in edits.items():
        y = edit(full)
        peak = float(np.abs(y).max())
        if peak > 1:
            raise ValueError(f"{song} {name} clips at {peak:.2f}.")
        sf.write(out / f"{name}.flac", y, SOURCE_SR, subtype="PCM_24")
        changes = [] if name.startswith("harmless") else [{"type": name, "amount": None, "stem": None}]
        versions.append({"id": name, "parent": FULL_MIX, "changes": changes})
    (out / "history.json").write_text(json.dumps({"song": song, "versions": versions}, indent=1), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("make", "separate", "measure"))
    ap.add_argument("--split", nargs="+", choices=tuple(HARMLESS), default=["tune", "check"])
    a = ap.parse_args()
    songs = [(split, song) for split in a.split for song in used(split)]
    if a.step == "separate":
        for split, song in songs:
            separate_song(f"{split}-extra", song)
            print(split, song, flush=True)
        return
    work, names = (make_song, "{}") if a.step == "make" else (measure_song, "{}-extra")
    with ProcessPoolExecutor(min(JOBS, 6)) as pool:
        list(pool.map(work, [names.format(split) for split, _ in songs], [song for _, song in songs]))


if __name__ == "__main__":
    main()
