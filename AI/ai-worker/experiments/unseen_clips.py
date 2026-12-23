"""Two extra sets of validation clips: `unseen`, edited with a tool that no version trains on, and `whole`, pitch shifts
by whole semitones. Most people shift by whole semitones, and then the music stays in tune, which hides the edit.

Usage:  python -m experiments.unseen_clips unseen|whole

SoX and Audacity cannot have this job: they are kept for the tests. AudioStretchy (BSD licence) uses time-domain
harmonic scaling, which repeats or drops whole periods of the sound."""

import random
import sys

import numpy as np
from audiostretchy.interface.tdhs import TDHSAudioStretch

import edits
import make_pool
from dataset import draw_ratio, draw_semitones, list_audio, split_by_artist
from edits import HEADROOM, SOURCE_SR, TRAIN_TOOLS, Step
from experiments.paths import DATA, SOURCES

TOOL = "audiostretchy"
LOWEST_HZ, HIGHEST_HZ = 55, 333  # the periods it looks for
EXCERPTS = 400


def audiostretchy(y: np.ndarray, rate: float, semitones: float) -> np.ndarray:
    played = round(SOURCE_SR * 2 ** (semitones / 12))
    ratio = played / SOURCE_SR / rate  # how much longer the sound gets
    stretcher = TDHSAudioStretch(SOURCE_SR // HIGHEST_HZ, SOURCE_SR // LOWEST_HZ, num_chans=1, flags=0)
    samples = np.clip(y * HEADROOM * 32767, -32768, 32767).astype(np.int16)
    out = np.zeros(stretcher.output_capacity(len(samples), ratio), dtype=np.int16)
    n = stretcher.process_samples(samples, len(samples), out, ratio)
    rest = np.zeros_like(out)
    done = np.concatenate([out[:n], rest[:stretcher.flush(rest)]]).astype(np.float32) / 32767 / HEADROOM
    return edits.resample(done, played, SOURCE_SR) if semitones else done


edits.EXTRA_TOOLS[TOOL] = audiostretchy


def draw(rng: random.Random, tools: tuple[str, ...]) -> list[Step]:
    if tools != (TOOL,):
        return [Step("pitch_shift", rng.choice([-1, 1]) * rng.randint(1, 5), rng.choice(tools))]
    if rng.random() < 0.5:
        return [Step("time_stretch", draw_ratio(rng), TOOL)]
    return [Step("pitch_shift", draw_semitones(rng), TOOL)]


make_pool.draw_edits = draw  # worker processes import this file again, so they draw the same way


def main() -> None:
    name = sys.argv[1]
    make_pool.POOLS[name] = ("val", EXCERPTS, {"unseen": (TOOL,), "whole": TRAIN_TOOLS}[name])
    _, songs = split_by_artist(list_audio(SOURCES / "train"), exclude=list_audio(SOURCES / "test"))
    make_pool.build(name, songs, DATA / "pools-v3", processes=4, echoes=[])


if __name__ == "__main__":
    main()
