"""A5: is a plain speed change by a held-out program really something new for the model?

Usage:  python -m article.speed_files

Subtracts the files that two programs make of the same song. The louder the rest, the more the programs differ."""

import csv
import random
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.fft import irfft, rfft, rfftfreq
from scipy.optimize import minimize_scalar

from article.common import RESULTS, SEED, drawn_again
from edits import HEADROOM, HELD_OUT_TOOL, SOURCE_SR, change_speed, time_stretch
from experiments.build_testsets import FINAL, RATES
from experiments.compare_histories import write_csv
from experiments.paths import FINAL_PREDICTIONS, JOBS

SONGS_PER_RATIO = 5
HEARD_HZ = 10_000  # the model hears up to 11 kHz
EDGE = SOURCE_SR // 2  # samples left out at both ends
SEEDS = (0, 1, 2)


def level_of_difference(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float]:
    """What is left of `b` after taking away `a`, in dB against `a`: whole band and below 10 kHz. Then the delay in samples."""
    n = min(len(a), len(b))
    n -= n % 2
    a, b = a[:n].astype(np.float64), b[:n].astype(np.float64)
    fa, fb, turns = rfft(a), rfft(b), 2j * np.pi * rfftfreq(n)
    whole = int(np.argmax(np.abs(irfft(fa * np.conj(fb), n))))
    whole = whole if whole < n // 2 else whole - n

    def rest(delay: float) -> tuple[np.ndarray, np.ndarray]:
        there, here = a[EDGE:-EDGE], irfft(fb * np.exp(-turns * delay), n)[EDGE:-EDGE]
        return there, here * (there @ here) / (here @ here) - there

    delay = minimize_scalar(lambda d: float(np.sum(rest(d)[1] ** 2)), bounds=(whole - 1, whole + 1), method="bounded",
                            options={"xatol": 1e-5}).x
    there, left = (np.abs(rfft(x * np.hanning(len(x)))) ** 2 for x in rest(delay))
    heard = rfftfreq(2 * (len(there) - 1), 1 / SOURCE_SR) < HEARD_HZ
    return (*(round(float(10 * np.log10(left[use].sum() / there[use].sum())), 1) for use in (heard | True, heard)), round(float(delay), 3))


def read(folder: str, song: str) -> np.ndarray:
    return sf.read(FINAL.exports / folder / f"{song}.wav", dtype="float32")[0] / HEADROOM


def compare_song(song: str, ratio: float) -> list[dict[str, object]]:
    y = read("excerpts", song)
    ours = change_speed(y, SOURCE_SR, ratio, HELD_OUT_TOOL)
    pairs = {"speed: SoX and Audacity (both held out)": (ours, read(f"resample_{ratio}_audacity", song)),
             "speed: SoX and librosa (in training)": (ours, change_speed(y, SOURCE_SR, ratio, "librosa")),
             "speed: SoX and soxr_mq (in training)": (ours, change_speed(y, SOURCE_SR, ratio, "soxr_mq")),
             "tempo: SoX and Audacity (both held out)": (time_stretch(y, SOURCE_SR, ratio, HELD_OUT_TOOL),
                                                         read(f"time_stretch_{ratio}_audacity", song)),
             "no edit: the song and its Audacity export": (y, read("export", song))}
    rows = []
    for name, (a, b) in pairs.items():
        whole, heard, delay = level_of_difference(a, b)
        rows.append({"pair": name, "song": song, "ratio": ratio, "difference_db": whole, "difference_below_10_khz_db": heard,
                     "delay_samples": delay, "length_difference_samples": len(b) - len(a)})
    return rows


def same_verdicts() -> list[dict[str, object]]:
    """Whether v3 says the same about the speed changes of both programs, in the saved answers of the final test."""
    rows = []
    for seed in SEEDS:
        with (FINAL_PREDICTIONS / f"v3_seed{seed}.csv").open(encoding="utf-8") as f:
            said = {(r["condition"], r["song"]): r for r in csv.DictReader(f) if r["edits"] == "resample"}
        pairs = [(said[f"resample {r} sox", song], said[f"resample {r} audacity", song])
                 for r in RATES for song in sorted({s for _, s in said})]
        rows.append({"seed": seed, "pairs": len(pairs), "same_verdict": sum(a["found"] == b["found"] for a, b in pairs),
                     "largest_score_difference": round(max(abs(float(a["score"]) - float(b["score"])) for a, b in pairs), 4)})
    return rows


def main() -> None:
    songs = sorted(Path(p).stem for p in (FINAL.exports / "excerpts").glob("*.wav"))
    chosen = random.Random(SEED).sample(songs, SONGS_PER_RATIO * len(RATES))
    jobs = [(song, RATES[i // SONGS_PER_RATIO]) for i, song in enumerate(chosen)]
    with ProcessPoolExecutor(min(JOBS, 6)) as pool:
        rows = [r for part in pool.map(compare_song, *zip(*jobs, strict=True)) for r in part]
    table = []
    for name in dict.fromkeys(r["pair"] for r in rows):
        here = [r for r in rows if r["pair"] == name]
        line: dict[str, object] = {"pair": name, "songs": len({r["song"] for r in here}), "pairs": len(here)}
        for column in ("difference_db", "difference_below_10_khz_db"):
            values = [float(r[column]) for r in here]
            middle, low, high = drawn_again(values, [str(r["song"]) for r in here], np.median)
            line |= {f"median_{column}": middle, f"{column}_low95": low, f"{column}_high95": high, f"loudest_{column}": max(values)}
        table.append(line)
    verdicts = same_verdicts()
    write_csv(RESULTS / "speed_files_pairs.csv", rows)
    write_csv(RESULTS / "speed_files_summary.csv", table)
    write_csv(RESULTS / "speed_files_verdicts.csv", verdicts)
    print(*table, *verdicts, sep="\n")


if __name__ == "__main__":
    main()
