"""The anomaly detection approach: learns what harmless copies look like and flags everything that is different.

It never sees a change while it learns, so it cannot say what was changed, only that something is unusual. Its limit
is set so that about 5 % of the harmless copies of songs it has not seen would be flagged."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from sklearn.covariance import LedoitWolf
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import NearestNeighbors
from sklearn.svm import OneClassSVM

from classify import Clues

FALSE_ALARMS = 0.05
FOLDS = 5
STEM_CLUES = ("gain", "own_tone", "eq", "fill", "unexplained")  # the largest over the stems
SMALLEST_SPREAD = 0.01  # a clue that is always 0 in harmless copies must not make a rounding error unusual
Score = Callable[[np.ndarray], np.ndarray]  # higher is more unusual


def features(song: Clues, stems: dict[str, Clues]) -> np.ndarray:
    largest = [max(abs(s[name]) for s in stems.values()) for name in STEM_CLUES] if stems else []
    return np.array([v for name, v in song.items() if not name.startswith("log_")] + largest)


def _largest_distance(x: np.ndarray) -> Score:
    """How far the most unusual single clue is from the normal range."""
    middle, spread = np.median(x, axis=0), np.maximum(x.std(axis=0), SMALLEST_SPREAD)
    return lambda new: np.abs((new - middle) / spread).max(axis=1)


def _covariance(x: np.ndarray) -> Score:
    spread = np.maximum(x.std(axis=0), SMALLEST_SPREAD)
    model = LedoitWolf().fit(x / spread)
    return lambda new: model.mahalanobis(new / spread)


def _forest(x: np.ndarray) -> Score:
    model = IsolationForest(n_estimators=300, random_state=0).fit(x)
    return lambda new: -model.score_samples(new)


def _support_vectors(x: np.ndarray) -> Score:
    middle, spread = np.median(x, axis=0), np.maximum(x.std(axis=0), SMALLEST_SPREAD)
    model = OneClassSVM(nu=FALSE_ALARMS).fit((x - middle) / spread)
    return lambda new: -model.decision_function((new - middle) / spread)


def _neighbours(x: np.ndarray) -> Score:
    """The distance to the fifth most similar harmless copy."""
    spread = np.maximum(x.std(axis=0), SMALLEST_SPREAD)
    model = NearestNeighbors(n_neighbors=5).fit(x / spread)
    return lambda new: model.kneighbors(new / spread)[0][:, -1]


METHODS: dict[str, Callable[[np.ndarray], Score]] = {
    "largest distance": _largest_distance, "covariance": _covariance, "isolation forest": _forest,
    "one-class SVM": _support_vectors, "neighbours": _neighbours}


@dataclass(frozen=True)
class Unusual:
    score: Score
    limit: float

    def flags(self, x: np.ndarray) -> np.ndarray:
        return self.score(x) > self.limit


def fit_unusual(method: str, harmless: np.ndarray, songs: np.ndarray) -> Unusual:
    """The limit comes from songs left out of the learning, because known songs always look more normal."""
    names, left_out = np.unique(songs), np.zeros(len(harmless))
    for fold in range(FOLDS):
        out = np.isin(songs, names[fold::FOLDS])
        left_out[out] = METHODS[method](harmless[~out])(harmless[out])
    return Unusual(METHODS[method](harmless), float(np.quantile(left_out, 1 - FALSE_ALARMS)))
