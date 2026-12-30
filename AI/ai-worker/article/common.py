"""What all scripts of this folder share: where results go, and ranges from drawing whole songs again."""

from collections.abc import Callable, Sequence
from pathlib import Path

import numpy as np

RESULTS = Path(__file__).parent / "results"
SEED = 0
DRAWS = 2000


def drawn_again(values: Sequence[float], songs: Sequence[str],
                statistic: Callable[[np.ndarray], float] = np.mean) -> tuple[float, float, float]:
    """The statistic with its 95 % range. The pairs of one song succeed and fail together, so whole songs are drawn."""
    values, names = np.asarray(values, dtype=float), np.asarray(songs)
    by_song = [values[names == s] for s in np.unique(names)]
    rng = np.random.default_rng(SEED)
    draws = [statistic(np.concatenate([by_song[i] for i in rng.integers(0, len(by_song), len(by_song))])) for _ in range(DRAWS)]
    low, high = np.percentile(draws, [2.5, 97.5])
    return round(float(statistic(values)), 4), round(float(low), 4), round(float(high), 4)


def percentile_90(values: np.ndarray) -> float:
    return float(np.percentile(values, 90))
