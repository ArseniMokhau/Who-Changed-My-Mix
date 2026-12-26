"""The rule-based approach: every type of change has a list of conditions, and all of them must hold.

The conditions were written by hand while looking at the tuning songs. `fit_limits` only chooses the numbers: the
limits with the best F1 on the tuning songs, one condition after the other. The result can be read as a sentence:
"a stem was made louder or quieter if its volume moved by more than this, and by far more than that of any other"."""

import numpy as np

from classify import SCOPES, Clues

Condition = tuple[str, str, float]  # clue, ">" or "<", limit
CONDITIONS: dict[str, tuple[tuple[str, str], ...]] = {
    "cut": (("cut", ">"),),
    "part_replaced": (("replaced", ">"), ("stem_came_or_went", "<")),
    "tempo": (("tempo", ">"),),
    "pitch": (("pitch", ">"),),
    "gain": (("gain", ">"), ("shared_gain", ">"), ("tempo", "<"), ("pitch", "<")),
    "eq": (("eq", ">"), ("stems_eq", ">"), ("fill", "<"), ("stem_came_or_went", "<"), ("tempo", "<"), ("pitch", "<")),
    "compression": (("squeeze", ">"), ("squeeze_fit", ">"), ("stems_squeeze_fit", ">"), ("stem_came_or_went", "<")),
    "reverb": (("fill", ">"), ("stems_fill", ">"), ("pitch", "<"), ("stem_came_or_went", "<")),
    "stem_added": (("came", ">"),),
    "stem_removed": (("went", ">"),),
    "stem_gain": (("gain", ">"), ("gain_lead", ">"), ("gain_to_noise", ">"), ("gain_to_tone", ">"), ("tempo_or_pitch", "<"),
                  ("stem_came_or_went", "<")),
    "stem_eq": (("eq", ">"), ("eq_lead", ">"), ("gain_to_noise", "<"), ("fill_lead", "<"), ("tempo_or_pitch", "<"),
                ("stem_came_or_went", "<")),
    "stem_reverb": (("fill", ">"), ("fill_lead", ">"), ("unexplained_lead", ">"), ("tempo_or_pitch", "<"), ("stem_came_or_went", "<")),
}
CANDIDATES = 60
ROUNDS = 4
assert CONDITIONS.keys() == SCOPES.keys()


def holds(clues: Clues, conditions: list[Condition]) -> bool:
    return all(clues[name] > limit if side == ">" else clues[name] < limit for name, side, limit in conditions)


def _f1(said: np.ndarray, right: np.ndarray) -> float:
    return 2 * float((said & right).sum()) / max(float(said.sum() + right.sum()), 1.0)


def fit_limits(kind: str, clues: list[Clues], right: np.ndarray) -> list[Condition]:
    """Changes one limit at a time. Of equally good limits it takes the middle one, far from both sides."""
    wanted = CONDITIONS[kind]
    values = [np.array([c[name] for c in clues]) * (1 if side == ">" else -1) for name, side in wanted]
    limits = [-np.inf] * len(wanted)
    for _ in range(ROUNDS):
        for i, value in enumerate(values):
            others = np.all([v > limit for j, (v, limit) in enumerate(zip(values, limits, strict=True)) if j != i] or [right | True],
                            axis=0)
            known = np.unique(np.quantile(value[right], np.linspace(0, 1, CANDIDATES)))
            rest = np.unique(np.quantile(value[~right], np.linspace(0, 1, CANDIDATES)))
            edges = np.unique(np.concatenate([known, rest]))
            tried = np.concatenate([[edges[0] - 1], (edges[1:] + edges[:-1]) / 2])
            scores = np.array([_f1(others & (value > limit), right) for limit in tried])
            best = np.flatnonzero(scores >= scores.max() - 1e-9)
            limits[i] = float(tried[best[len(best) // 2]])
    return [(name, side, round(limit if side == ">" else -limit, 4)) for (name, side), limit in zip(wanted, limits, strict=True)]
