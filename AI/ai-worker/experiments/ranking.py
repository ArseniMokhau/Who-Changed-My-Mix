"""Ranks every trained version on the validation songs at the same false alarm rate, which the thresholds alone do not give.

Usage:  python -m experiments.ranking                                       every version and seed with saved weights
        python -m experiments.ranking --together v3+v3+v3 v3+v4_phase       also the mean answer of several models

One model that flags more edits may only be less careful. Here each model gets the threshold that flags the same
share of unedited excerpts, dry and in the church, and then the edits it finds are counted. The table goes to
`history/ranking.csv`; the answers are kept next to the clips, so a second run is quick."""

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
FALSE_ALARMS = (0.01, 0.05)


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


def ranked_above(edited: np.ndarray, unedited: np.ndarray) -> float:
    """Chance that an edited excerpt scores higher than an unedited one (ROC AUC); 0.5 is guessing."""
    both = np.sort(unedited)
    return float((np.searchsorted(both, edited, "left") + np.searchsorted(both, edited, "right")).mean() / 2 / len(both))


def threshold_for(unedited: np.ndarray, share: float) -> float:
    """The lowest threshold that flags at most this share of the unedited excerpts."""
    return float(np.sort(unedited)[::-1][int(share * len(unedited))])


def ranking_row(name: str, scores: dict[str, np.ndarray], edited: dict[str, np.ndarray]) -> dict[str, object]:
    top = {n: s.max(axis=1) for n, s in scores.items()}
    unedited = np.concatenate([top[n][~edited[n]] for n in top])
    groups = {"dry": top["val"][edited["val"]], "church": top["rooms"][edited["rooms"]], "unseen": top["unseen"], "whole": top["whole"]}
    row: dict[str, object] = {"model": name, "auc": round(ranked_above(groups["dry"], unedited), 4)}
    for share in FALSE_ALARMS:
        limit = threshold_for(unedited, share)
        row |= {f"{group}_at_{share:.0%}": round(float((s > limit).mean()), 4) for group, s in groups.items()}
    return row


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--together", nargs="*", default=[], help="versions joined by +; a repeated version takes its next seed")
    a = ap.parse_args()
    edited = {n: np.array([bool(kinds) for kinds in excerpt_steps(CHECKS, n)]) for n in CHECK_SETS}
    rows = []
    for folder in sorted(p for p in HISTORY.iterdir() if p.is_dir()):
        for weights in sorted((WEIGHTS / folder.name).glob("seed*.pt")):
            seed = int(weights.stem.removeprefix("seed"))
            rows.append(ranking_row(f"{folder.name} seed {seed}", excerpt_scores(folder.name, seed), edited))
    for group in a.together:
        versions = group.split("+")
        members = [excerpt_scores(v, versions[:i].count(v)) for i, v in enumerate(versions)]
        rows.append(ranking_row(group, {n: np.mean([m[n] for m in members], axis=0) for n in CHECK_SETS}, edited))
    with (HISTORY / "ranking.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    for r in rows:
        print(f"{r['model']!s:36s}" + "".join(f"{v:>9}" for k, v in r.items() if k != "model"))
    print("columns:", *list(rows[0])[1:])


if __name__ == "__main__":
    main()
