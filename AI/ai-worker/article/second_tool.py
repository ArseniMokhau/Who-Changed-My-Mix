"""A3: does the naming also work when another program made the change?

Usage:  python -m article.second_tool make|separate|measure|score [--trial]

make      repeats nine branches of every history with FFmpeg and Audacity, with the amounts of history.json, in {split}-tools/
separate  splits them into stems (graphics card)
measure   asks the program about them and about the SoX files that exist
score     writes the tables

`--trial` takes the first song of each split."""

import argparse
import json
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import freqz

from article.audacity import AudacityEffects
from article.common import RESULTS, drawn_again
from article.speed_files import level_of_difference
from article.strength import pair_row
from edits import SOURCE_SR, Step, _ffmpeg, _pipe, load_echo, pitch_shift, sox, time_stretch
from experiments.audacity import effect
from experiments.compare_histories import LEVELS, separate_song, write_csv
from experiments.extra_pairs import FULL_MIX, used
from experiments.histories import STEMS, level_db
from experiments.paths import ECHOES, HISTORIES, JOBS
from report import report_from

SPLITS = ("check", "final")
ROWS, DRY, WET = HISTORIES / "tools-rows", HISTORIES / "tools-audacity" / "in", HISTORIES / "tools-audacity" / "out"
BRANCHES = tuple(f"v3-{b}" for b in ("gain", "eq", "compression", "reverb", "stem-gain", "stem-eq", "stem-reverb", "tempo", "pitch"))
FFMPEG, AUDACITY, SOX = "ffmpeg", "audacity", "sox"
ECHO = ECHOES / "york" / "MRIR_YM_S2_DO_Sw_R05_Bformat.wav"  # York Minster, in no training and no earlier test
DIRECT_SEC = 0.005  # the start of the echo is the dry sound itself
ATTACK_MS, RELEASE_MS = 5, 100
CURVE_HZ = np.round(np.geomspace(20, 20000, 40))
MEASURES = ("right", "exactly_right", "noticed")


def history(split: str, song: str) -> dict[str, dict]:
    """The single true change of every branch."""
    versions = json.loads((HISTORIES / split / song / "history.json").read_text(encoding="utf-8"))["versions"]
    return {v["id"]: v["changes"][0] for v in versions if v["id"] in BRANCHES}


def read(split: str, song: str, name: str) -> np.ndarray:
    return sf.read(HISTORIES / split / song / f"{name}.flac", dtype="float32")[0]


def dry_sound(split: str, song: str, change: dict) -> tuple[str, np.ndarray]:
    """What the effect is put on: a stem or the full mix."""
    name = f"stem-{change['stem']}" if change["stem"] else FULL_MIX
    return name, read(split, song, name)


def band_and_db(change: dict) -> tuple[str, float]:
    kind, db = str(change["amount"]).split()
    return kind, float(db)


def depth_and_ratio(change: dict) -> tuple[float, float]:
    depth, _, ratio = str(change["amount"]).split()
    return float(depth), float(ratio.removesuffix(":1"))


def threshold_db(y: np.ndarray, change: dict) -> float:
    return float(20 * np.log10(np.abs(y).max() + 1e-9)) - depth_and_ratio(change)[0]


def curve_of_sox(kind: str, db: float) -> np.ndarray:
    """What the equaliser of SoX does at CURVE_HZ, in dB (Bristow-Johnson's filters, as in its source)."""
    centre, a = {"bass": 150, "mid": 1500, "treble": 5000}[kind], 10 ** (db / 40)
    w = 2 * np.pi * centre / SOURCE_SR
    if kind == "mid":
        alpha = np.sin(w) / 2
        top, bottom = [1 + alpha * a, -2 * np.cos(w), 1 - alpha * a], [1 + alpha / a, -2 * np.cos(w), 1 - alpha / a]
    else:
        alpha = np.sin(w) / 2 * np.sqrt((a + 1 / a) * (1 / 0.5 - 1) + 2)
        s, c, root = 1 if kind == "bass" else -1, np.cos(w), 2 * np.sqrt(a) * alpha
        top = [a * ((a + 1) - s * (a - 1) * c + root), 2 * s * a * ((a - 1) - s * (a + 1) * c), a * ((a + 1) - s * (a - 1) * c - root)]
        bottom = [(a + 1) + s * (a - 1) * c + root, -2 * s * ((a - 1) + s * (a + 1) * c), (a + 1) + s * (a - 1) * c - root]
    return 20 * np.log10(np.abs(freqz(top, bottom, worN=CURVE_HZ, fs=SOURCE_SR)[1]))


def recorded_reverb(y: np.ndarray, room: float, echo_file: Path) -> np.ndarray:
    """The dry sound plus the echo of a real church, as loud as the reverb SoX makes for this pair."""
    raw = ["-f", "f32le", "-ac", "1", "-ar", str(SOURCE_SR)]
    wet = _pipe(["ffmpeg", "-loglevel", "error", *raw, "-i", "-", "-i", str(echo_file), "-filter_complex",
                 "[0:a][1:a]afir=dry=0:wet=1", *raw, "-"], y)[:len(y)]
    wanted = level_db(sox(y, SOURCE_SR, "reverb", "-w", "50", "50", str(round(100 * room)))[:len(y)])
    return y + np.pad(wet, (0, len(y) - len(wet))) * 10 ** ((wanted - level_db(wet)) / 20)


def with_ffmpeg(y: np.ndarray, change: dict, echo_file: Path) -> np.ndarray:
    kind, amount = change["type"].removeprefix("stem_"), change["amount"]
    if kind == "gain":
        return _ffmpeg(y, SOURCE_SR, f"volume={amount}dB:precision=float")
    if kind == "eq":
        band, db = band_and_db(change)
        return _ffmpeg(y, SOURCE_SR, {"bass": f"bass=g={db}:f=150:t=s:w=0.5", "treble": f"treble=g={db}:f=5000:t=s:w=0.5",
                                      "mid": f"equalizer=f=1500:t=q:w=1.0:g={db}"}[band])  # the widths of SoX
    if kind == "compression":
        quieter = 2 * y  # _ffmpeg halves what it gets, and the threshold needs the real level
        limit = 10 ** (threshold_db(y, change) / 20)
        return _ffmpeg(quieter, SOURCE_SR, f"acompressor=threshold={limit}:ratio={depth_and_ratio(change)[1]}"
                                           f":attack={ATTACK_MS}:release={RELEASE_MS}") / 2
    if kind == "reverb":
        return recorded_reverb(y, amount, echo_file)
    return time_stretch(y, SOURCE_SR, amount, FFMPEG) if kind == "tempo" else pitch_shift(y, SOURCE_SR, amount, FFMPEG)


def audacity_command(y: np.ndarray, change: dict) -> str:
    kind, amount = change["type"].removeprefix("stem_"), change["amount"]
    if kind == "gain":
        return f"Amplify: Ratio={10 ** (amount / 20):.6f} AllowClipping=0"
    if kind == "eq":
        # whole Hz and two decimals: the script pipe takes about 1,000 characters
        points = " ".join(f"f{i}={hz:.0f} v{i}={db:.2f}" for i, (hz, db) in
                          enumerate(zip(CURVE_HZ, curve_of_sox(*band_and_db(change)), strict=True)))
        return f"FilterCurve: {points} FilterLength=8191 InterpolateLin=0 InterpolationMethod=B-spline"
    if kind == "compression":
        return (f"Compressor: thresholdDb={threshold_db(y, change):.3f} compressionRatio={depth_and_ratio(change)[1]} "
                f"attackMs={ATTACK_MS} releaseMs={RELEASE_MS} makeupGainDb=0")
    if kind == "reverb":
        return (f"Reverb: RoomSize={round(100 * amount)} Delay=0 Reverberance=50 HfDamping=50 ToneLow=100 ToneHigh=100 "
                "WetGain=0 DryGain=0 StereoWidth=100 WetOnly=0")
    return effect(Step({"tempo": "time_stretch", "pitch": "pitch_shift"}[kind], amount, AUDACITY))


def finished(split: str, song: str, change: dict, dry: np.ndarray, made: np.ndarray) -> np.ndarray:
    """The whole mix with the changed sound in it."""
    if change["type"] != "tempo":
        made = np.pad(made[:len(dry)], (0, max(0, len(dry) - len(made))))
    if change["type"] == "compression":
        made = made * 10 ** ((level_db(dry) - level_db(made)) / 20)  # as in histories.py
    if not change["stem"]:
        return made
    return sum((made if s == change["stem"] else read(split, song, f"stem-{s}")) for s in STEMS)


def save(split: str, song: str, name: str, tool: str, y: np.ndarray) -> None:
    out = HISTORIES / f"{split}-tools" / song / f"{tool}-{name}.flac"
    out.parent.mkdir(parents=True, exist_ok=True)
    if (peak := float(np.abs(y).max())) > 1:
        raise ValueError(f"{song} {tool} {name} clips at {peak:.2f}.")
    sf.write(out, y, SOURCE_SR, subtype="PCM_24")


def ffmpeg_song(split: str, song: str, echo_file: Path) -> None:
    """Also writes the dry sounds that Audacity will open."""
    for name, change in history(split, song).items():
        what, dry = dry_sound(split, song, change)
        save(split, song, name, FFMPEG, finished(split, song, change, dry, with_ffmpeg(dry, change, echo_file)))
        sf.write(DRY / f"{split}__{song}__{what}.wav", dry, SOURCE_SR, subtype="FLOAT")


def finish_song(split: str, song: str) -> None:
    """Takes over Audacity's files, and writes how far every file is from its partner made with SoX."""
    out, changes = HISTORIES / f"{split}-tools" / song, history(split, song)
    if (out / "history.json").exists():
        return
    entries = [{"id": FULL_MIX, "parent": None, "changes": []}]
    sf.write(out / f"{FULL_MIX}.flac", read(split, song, FULL_MIX), SOURCE_SR, subtype="PCM_24")
    for name, change in changes.items():
        _, dry = dry_sound(split, song, change)
        made = sf.read(WET / f"{split}__{song}__{name}.wav", dtype="float32")[0]
        save(split, song, name, AUDACITY, finished(split, song, change, dry, made))
        partner = read(split, song, name)
        for tool in (FFMPEG, AUDACITY):
            y = sf.read(out / f"{tool}-{name}.flac", dtype="float32")[0]
            entries.append({"id": f"{tool}-{name}", "parent": FULL_MIX, "changes": [change], "to_sox_db": level_of_difference(partner, y)[0]})
    (out / "history.json").write_text(json.dumps({"song": song, "versions": entries}, indent=1), encoding="utf-8")


def make(jobs: list[tuple[str, str]]) -> None:
    DRY.mkdir(parents=True, exist_ok=True)
    echo = load_echo(ECHO)
    echo = echo[int(np.abs(echo).argmax()):]
    echo[:int(DIRECT_SEC * SOURCE_SR)] = 0
    echo_file = DRY / "echo.wav"
    sf.write(echo_file, echo, SOURCE_SR, subtype="FLOAT")
    todo = [job for job in jobs if not (HISTORIES / f"{job[0]}-tools" / job[1] / "history.json").exists()]
    with ProcessPoolExecutor(min(JOBS, 6)) as pool:
        list(pool.map(ffmpeg_song, *zip(*todo, strict=True), [echo_file] * len(todo)))
    with AudacityEffects() as program:  # one window, so one after another
        for split, song in todo:
            for name, change in history(split, song).items():
                what, dry = dry_sound(split, song, change)
                program.apply(DRY / f"{split}__{song}__{what}.wav", audacity_command(dry, change), WET / f"{split}__{song}__{name}.wav")
    with ProcessPoolExecutor(min(JOBS, 6)) as pool:
        list(pool.map(finish_song, *zip(*todo, strict=True)))


def measure_song(split: str, song: str) -> None:
    out = ROWS / f"{split}__{song}.json"
    if out.exists():
        return
    out.parent.mkdir(exist_ok=True)
    saved = json.loads((HISTORIES / f"{split}-tools" / song / "history.json").read_text(encoding="utf-8"))["versions"]
    distance = {v["id"]: v.get("to_sox_db", "") for v in saved}

    def said(group: str, version: str) -> dict:
        with np.load(LEVELS / f"{group}__{song}.npz") as file:
            known = [dict(zip(("mix", *STEMS), file[v].astype(np.float64), strict=True)) for v in (FULL_MIX, version)]
        return report_from(read(group, song, FULL_MIX), read(group, song, version), *known)

    rows = []
    for name, change in history(split, song).items():
        for tool, group, version in ((SOX, split, name), (FFMPEG, f"{split}-tools", f"{FFMPEG}-{name}"),
                                     (AUDACITY, f"{split}-tools", f"{AUDACITY}-{name}")):
            rows.append({"tool": tool, "split": split, "song": song, "version": name, **pair_row(change, said(group, version)),
                         "difference_to_sox_db": distance.get(version, "")})
    out.write_text(json.dumps(rows), encoding="utf-8")


def summary(rows: list[dict], tool: str, kind: str) -> dict[str, object]:
    by_song: dict[str, Callable[[str], bool]] = {}
    for t in (tool, SOX):
        by_song[t] = {(r["song"], r["type"]): r for r in rows if r["tool"] == t and kind in (r["type"], "all nine types")}
    mine, theirs = by_song[tool], by_song[SOX]
    songs = [song for song, _ in mine]
    line: dict[str, object] = {"tool": tool, "type": kind, "songs": len(set(songs)), "pairs": len(mine)}
    for m in MEASURES:
        value, low, high = drawn_again([r[m] for r in mine.values()], songs)
        line |= {m: value, f"{m}_low95": low, f"{m}_high95": high}
        value, low, high = drawn_again([float(r[m]) - float(theirs[key][m]) for key, r in mine.items()], songs)
        line |= {f"{m}_minus_sox": value, f"{m}_minus_sox_low95": low, f"{m}_minus_sox_high95": high}
    errors = [float(r["amount_error"]) for r in mine.values() if r["amount_error"] != ""]
    distances = [float(r["difference_to_sox_db"]) for r in mine.values() if r["difference_to_sox_db"] != ""]
    one_unit = kind != "all nine types" and errors
    return line | {"amount_error_median": round(float(np.median(errors)), 3) if one_unit else "",
                   "difference_to_sox_db_median": round(float(np.median(distances)), 1) if distances else ""}


def score() -> None:
    rows = [r for f in sorted(ROWS.glob("*.json")) for r in json.loads(f.read_text(encoding="utf-8"))]
    kinds = [*dict.fromkeys(r["type"] for r in rows), "all nine types"]
    table = [summary(rows, tool, kind) for tool in (SOX, FFMPEG, AUDACITY) for kind in kinds]
    write_csv(RESULTS / "second_tool_pairs.csv", rows)
    write_csv(RESULTS / "second_tool_summary.csv", table)
    for r in table:
        print(*(r[k] for k in ("tool", "type", "pairs", "right", "exactly_right", "noticed", "right_minus_sox", "right_minus_sox_low95",
                               "right_minus_sox_high95", "difference_to_sox_db_median")))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("make", "separate", "measure", "score"))
    ap.add_argument("--trial", action="store_true")
    a = ap.parse_args()
    jobs = [(split, song) for split in SPLITS for song in used(split)[:1 if a.trial else None]]
    if a.step == "make":
        make(jobs)
    elif a.step == "separate":
        for split, song in jobs:
            separate_song(f"{split}-tools", song)
            print(split, song, flush=True)
    elif a.step == "measure":
        with ProcessPoolExecutor(JOBS) as pool:
            list(pool.map(measure_song, *zip(*jobs, strict=True)))
    else:
        score()


if __name__ == "__main__":
    main()
