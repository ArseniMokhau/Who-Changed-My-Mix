"""Ranks every trained version on the validation songs without a threshold.

Usage:  python -m experiments.ranking                                       every version and seed with saved weights
        python -m experiments.ranking --together v3+v3+v3 v3+v4_phase       also the mean answer of several models

One model that flags more edits may only be less careful. The rank score does not depend on that: it is the chance that
an edited excerpt scores higher than an unedited one (ROC AUC, 0.5 is guessing). A shared false alarm rate was tried
first, but with 15 songs one or two of them decide where a 1 % limit lies.

`history/ranking.csv` has one row per model. `history/difference.csv` compares each version with v3 on songs drawn again
and again, so it shows whether a difference would survive other songs. The answers are kept next to the clips."""

import argparse
import csv
import importlib

import numpy as np
import torch

from dataset import Pool
from detector import calibrate
from experiments.lab import CHECK_SETS, CHECKS, CLIPS_PER_EXCERPT, HISTORY, excerpt_steps, pool_answers
from experiments.paths import DATA, WEIGHTS
from model import EDITS

SCORES = DATA / "scores"
REFERENCE = "v3"
DRAWS = 500
Scores = dict[str, np.ndarray]


def excerpt_scores(version: str, seed: int) -> dict[str, np.ndarray]:
    """The calibrated answers of one model for every excerpt, one array (excerpts, edits) per check set."""
    kept = SCORES / f"{version}_seed{seed}.npz"
    weights = WEIGHTS / version / f"seed{seed}.pt"
    if not kept.exists() or kept.stat().st_mtime < weights.stat().st_mtime:
        module = importlib.import_module(f"experiments.history.{version}.version")
        saved = torch.load(weights, map_location="cuda")
        model = module.build().to("cuda")
        model.load_state_dict(saved["state_dict"])
        probs = {n: calibrate(pool_answers(module, model, Pool(CHECKS, n)), np.array(saved["thresholds"])) for n in CHECK_SETS}
        SCORES.mkdir(exist_ok=True)
        np.savez(kept, **{n: p.reshape(-1, CLIPS_PER_EXCERPT, len(EDITS)).mean(axis=1) for n, p in probs.items()})
    with np.load(kept) as f:
        return {n: f[n] for n in CHECK_SETS}


def ranked_above(edited: np.ndarray, unedited: np.ndarray, edited_weights: np.ndarray | None = None,
                 unedited_weights: np.ndarray | None = None) -> float:
    """Chance that an edited excerpt scores higher than an unedited one (ROC AUC); 0.5 is guessing."""
    edited_weights = np.ones(len(edited)) if edited_weights is None else edited_weights
    unedited_weights = np.ones(len(unedited)) if unedited_weights is None else unedited_weights
    order = np.argsort(unedited)
    below = np.concatenate([[0.0], np.cumsum(unedited_weights[order])])
    wins = (below[np.searchsorted(unedited[order], edited, "left")] + below[np.searchsorted(unedited[order], edited, "right")]) / 2
    return float((wins * edited_weights).sum() / edited_weights.sum() / below[-1])


def excerpt_songs(name: str) -> np.ndarray:
    with (CHECKS / f"{name}.csv").open(encoding="utf-8") as f:
        return np.array([row["song"] for row in csv.DictReader(f)][::CLIPS_PER_EXCERPT])


def rank_scores(scores: Scores, edited: Scores, weights: Scores | None = None) -> dict[str, float]:
    """One score per check set. The unedited excerpts of all sets, dry and in the church, are the comparison each time."""
    top = {n: s.max(axis=1) for n, s in scores.items()}
    weights = weights or {n: np.ones(len(t)) for n, t in top.items()}
    unedited, unedited_weights = (np.concatenate([v[n][~edited[n]] for n in top]) for v in (top, weights))
    return {n: ranked_above(top[n][edited[n]], unedited, weights[n][edited[n]], unedited_weights) for n in top}


def differences(models: dict[str, list[Scores]], edited: Scores, songs: Scores) -> list[dict[str, object]]:
    """Mean difference to the reference, with the range that holds 95 % of the draws of songs."""
    names, rng = np.unique(songs["val"]), np.random.default_rng(0)
    draws: dict[str, list[list[float]]] = {v: [] for v in models}
    for _ in range(DRAWS):
        drawn = rng.choice(names, len(names))
        weights = {n: np.array([(drawn == name).sum() for name in names], float)[np.searchsorted(names, s)] for n, s in songs.items()}
        for v, seeds in models.items():
            draws[v].append(np.mean([list(rank_scores(s, edited, weights).values()) for s in seeds], axis=0).tolist())
    rows: list[dict[str, object]] = []
    for v, seeds in models.items():
        if v == REFERENCE:
            continue
        change = np.array(draws[v]) - np.array(draws[REFERENCE])
        low, high = np.percentile(change, [2.5, 97.5], axis=0)
        mean = [np.mean([list(rank_scores(s, edited).values()) for s in group], axis=0) for group in (seeds, models[REFERENCE])]
        rows += [{"version": v, "seeds": len(seeds), "set": n, "difference": round(float(mean[0][i] - mean[1][i]), 4),
                  "low95": round(float(low[i]), 4), "high95": round(float(high[i]), 4)} for i, n in enumerate(CHECK_SETS)]
    return rows


def write_table(name: str, rows: list[dict[str, object]]) -> None:
    with (HISTORY / name).open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print("\n" + " ".join(f"{k:>12}" for k in rows[0]))
    for r in rows:
        print(" ".join(f"{v!s:>12}" for v in r.values()))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--together", nargs="*", default=[], help="versions joined by +; a repeated version takes its next seed")
    a = ap.parse_args()
    edited = {n: np.array([bool(kinds) for kinds in excerpt_steps(CHECKS, n)]) for n in CHECK_SETS}
    models: dict[str, list[Scores]] = {}
    rows: list[dict[str, object]] = []
    for folder in sorted(p for p in HISTORY.iterdir() if p.is_dir()):
        seeds = sorted(int(w.stem.removeprefix("seed")) for w in (WEIGHTS / folder.name).glob("seed*.pt"))
        models[folder.name] = [excerpt_scores(folder.name, seed) for seed in seeds]
        rows += [{"model": f"{folder.name} seed {seed}"} | {n: round(v, 4) for n, v in rank_scores(s, edited).items()}
                 for seed, s in zip(seeds, models[folder.name], strict=True)]
    for group in a.together:
        versions = group.split("+")
        members = [models[v][versions[:i].count(v)] for i, v in enumerate(versions)]
        mean = {n: np.mean([m[n] for m in members], axis=0) for n in CHECK_SETS}
        rows.append({"model": group} | {n: round(v, 4) for n, v in rank_scores(mean, edited).items()})
    write_table("ranking.csv", rows)
    write_table("difference.csv", differences(models, edited, {n: excerpt_songs(n) for n in CHECK_SETS}))


if __name__ == "__main__":
    main()
