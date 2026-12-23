"""Splits the songs, draws random edits and serves the prepared training clips."""

import csv
import json
import math
import random
from collections.abc import Iterator, Sequence
from pathlib import Path

import numpy as np
import torch

from edits import RESAMPLERS, TRAIN_TOOLS, Step
from model import EDITS

EXTS = {".wav", ".mp3", ".flac", ".ogg"}
MAX_RATIO = 1.5  # speed ratios from 1/1.5 to 1.5
MAX_STEPS = 6.0  # semitones
SMALL_SHARE = 0.35  # share of edits that are hard to hear
# What happens to a clip, and how often
RECIPES = {
    (): 0.31,
    ("time_stretch",): 0.19,
    ("pitch_shift",): 0.19,
    ("resample",): 0.19,
    ("time_stretch", "pitch_shift"): 0.12,
}
REVERB_SHARE = 0.3  # share of clips with reverb or a strong echo, edited or not, so that it says nothing about the answer
CONVERT_SHARE = 0.2  # share of clips that were at another sample rate for a while, edited or not


def list_audio(root: str | Path) -> list[str]:
    return sorted(str(p) for p in Path(root).rglob("*") if p.suffix.lower() in EXTS)


def artist(path: str) -> str:
    """MUSDB18 names its files `Artist - Title`."""
    return Path(path).stem.split(" - ")[0].strip().lower()


def split_by_artist(files: Sequence[str], exclude: Sequence[str] = (), val_frac: float = 0.15,
                    seed: int = 42) -> tuple[list[str], list[str]]:
    """Training and validation songs that share no artist. Artists of the `exclude` files (the test songs) are dropped."""
    banned = {artist(f) for f in exclude}
    by_artist: dict[str, list[str]] = {}
    for f in files:
        if artist(f) not in banned:
            by_artist.setdefault(artist(f), []).append(f)
    names = sorted(by_artist)
    random.Random(seed).shuffle(names)
    target = round(val_frac * sum(len(v) for v in by_artist.values()))
    val: list[str] = []
    while names and len(val) < target:
        val += by_artist[names.pop()]
    return sorted(f for name in names for f in by_artist[name]), sorted(val)


def draw_ratio(rng: random.Random) -> float:
    """A speed ratio: often a small change of 1 to 5 %, otherwise up to 1.5 times."""
    small, large = math.log(1.01), math.log(1.05)
    low, high = (small, large) if rng.random() < SMALL_SHARE else (large, math.log(MAX_RATIO))
    return math.exp(rng.choice([-1, 1]) * rng.uniform(low, high))


def draw_semitones(rng: random.Random) -> float:
    low, high = (0.2, 1.0) if rng.random() < SMALL_SHARE else (1.0, MAX_STEPS)
    return rng.choice([-1, 1]) * rng.uniform(low, high)


def draw_edits(rng: random.Random, tools: Sequence[str] = TRAIN_TOOLS) -> list[Step]:
    """The edits of one training clip. Each edit picks its own tool."""
    recipe = rng.choices(list(RECIPES), weights=list(RECIPES.values()))[0]
    draw = {"time_stretch": draw_ratio, "resample": draw_ratio, "pitch_shift": draw_semitones}
    return add_noise_steps(rng, [Step(kind, draw[kind](rng), rng.choice(RESAMPLERS if kind == "resample" else tools))
                                 for kind in recipe])


def add_noise_steps(rng: random.Random, steps: list[Step]) -> list[Step]:
    """Sometimes a reverb, an echo or a new sample rate: before the edits, as in an edited live recording, or after them."""
    extra = []
    if rng.random() < REVERB_SHARE:
        extra.append(Step("reverb", rng.uniform(0.1, 0.95), "pedalboard") if rng.random() < 0.5
                     else Step("echo", rng.randrange(2**31), "generated"))
    if rng.random() < CONVERT_SHARE:
        extra.append(Step("convert", rng.choice([22050, 32000, 48000]), rng.choice(RESAMPLERS)))
    for step in extra:
        steps = [step, *steps] if rng.random() < 0.5 else [*steps, step]
    return steps


def targets(kinds: Sequence[str]) -> list[float]:
    return [float(edit in kinds) for edit in EDITS]


class Pool:
    """Prepared 4 s clips (int16) with their answers. Read from disk when needed: the file is larger than free memory."""

    def __init__(self, folder: Path, name: str) -> None:
        self.clips = np.load(folder / f"{name}.npy", mmap_mode="r")
        with (folder / f"{name}.csv").open(encoding="utf-8") as f:
            self.kinds = [[s["kind"] for s in json.loads(row["steps"])] for row in csv.DictReader(f)]
        self.y = torch.tensor([targets(k) for k in self.kinds])

    def batches(self, size: int, segment_len: int, device: str,
                rng: torch.Generator | None = None) -> Iterator[tuple[torch.Tensor, torch.Tensor]]:
        """With `rng`: shuffled, a random crop, a random volume and a little noise. Without: the middle crop."""
        n, spare = len(self.clips), self.clips.shape[1] - segment_len
        order = torch.randperm(n, generator=rng) if rng else torch.arange(n)
        for ids in order.split(size):
            x = torch.from_numpy(self.clips[ids.numpy()]).to(device).float() / 32767
            starts = torch.randint(0, spare + 1, (len(ids),), generator=rng) if rng else torch.full((len(ids),), spare // 2)
            x = x.gather(1, starts.to(device)[:, None] + torch.arange(segment_len, device=device))
            if rng:
                gain = torch.empty(len(ids), 1).uniform_(0.6, 1.0, generator=rng)
                level = torch.empty(len(ids), 1).uniform_(0, 0.003, generator=rng)
                noise_rng = torch.Generator(device).manual_seed(int(torch.randint(0, 2**62, (1,), generator=rng)))
                x = x * gain.to(device) + torch.randn(x.shape, generator=noise_rng, device=device) * level.to(device)
            yield x, self.y[ids].to(device)
