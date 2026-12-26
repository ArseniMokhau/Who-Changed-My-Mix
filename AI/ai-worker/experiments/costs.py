"""What one comparison costs in time, memory and electricity.

Usage:  python -m experiments.costs analysis path/to/musdb18 | writer MODEL URL

analysis  report.py on three whole songs; with CUDA_VISIBLE_DEVICES=-1 in front it uses the CPU
writer    the language model on the reports of the final songs, one at a time

The electricity is that of the graphics card alone, read from nvidia-smi twice per second. The rest of the computer is
not measured, so on the CPU there is no such number."""

import argparse
import json
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np
import torch

import measures
from experiments.compare_histories import write_csv
from experiments.compare_texts import answer, load_reports
from experiments.histories import read_stems, songs_of
from experiments.paths import RESULTS
from facts import facts_of
from language_model import LlmSettings
from report import report

SONGS = 3
TEXTS = 40
IDLE_SEC = 10
QUIETER = 0.8


def watts() -> float:
    out = subprocess.run(["nvidia-smi", "--query-gpu=power.draw", "--format=csv,noheader,nounits"], capture_output=True, check=True, text=True)
    return float(out.stdout.splitlines()[0])


def mean_watts(work: Callable[[], object]) -> float:
    readings, done = [], threading.Event()

    def read() -> None:
        while not done.wait(0.5):
            readings.append(watts())

    reader = threading.Thread(target=read)
    reader.start()
    try:
        work()
    finally:
        done.set()
        reader.join()
    return float(np.mean(readings))


def analysis(musdb: Path) -> None:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    rows = []
    songs = [sum(read_stems(p).values()) for p in songs_of("check", musdb)[:SONGS]]
    report(songs[0][:10 * measures.SR], songs[0][:10 * measures.SR])  # loads the model
    idle = mean_watts(lambda: time.sleep(IDLE_SEC)) if device == "cuda" else 0.0
    for y in songs:
        start = time.perf_counter()
        used = mean_watts(lambda y=y: report(y, y * QUIETER))
        seconds = time.perf_counter() - start
        rows.append({"device": device, "song_seconds": round(len(y) / measures.SR), "seconds": round(seconds, 1),
                     "idle_watts": round(idle, 1) or "", "mean_watts": round(used, 1) if device == "cuda" else "",
                     "watt_hours_above_idle": round((used - idle) * seconds / 3600, 4) if device == "cuda" else ""})
    write_csv(RESULTS / f"costs_analysis_{device}.csv", rows)
    print(*rows, sep="\n")


def writer(settings: LlmSettings) -> None:
    facts = [f for g in ("final", "final-mixed") for r in load_reports(g) if (f := facts_of(r["report"]))]
    chosen = [facts[i] for i in np.linspace(0, len(facts) - 1, TEXTS).astype(int)]
    answer(settings, chosen[0])  # loads the model
    idle = mean_watts(lambda: time.sleep(IDLE_SEC))
    answers: list[dict] = []
    start = time.perf_counter()
    used = mean_watts(lambda: answers.extend(answer(settings, f) for f in chosen))
    seconds = (time.perf_counter() - start) / TEXTS
    good = [a for a in answers if "text" in a]
    row = {"model": settings.model, "texts": TEXTS, "seconds_each": round(seconds, 2),
           **{f"mean_{k}": round(float(np.mean([a[k] for a in good])), 1) for k in ("tokens_in", "tokens_out")},
           "idle_watts": round(idle, 1), "mean_watts": round(used, 1), "watt_hours_above_idle_each": round((used - idle) * seconds / 3600, 5)}
    write_csv(RESULTS / "costs_writer.csv", [row])
    print(json.dumps(row))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("analysis", "writer"))
    ap.add_argument("rest", nargs="+", help="analysis: the folder; writer: model and address")
    a = ap.parse_args()
    if a.step == "analysis":
        analysis(Path(a.rest[0]))
    else:
        model, url = a.rest
        writer(LlmSettings(url, model, 300))


if __name__ == "__main__":
    main()
