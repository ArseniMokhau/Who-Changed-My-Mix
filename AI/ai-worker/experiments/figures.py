"""Draws the figures for the article and saves the numbers behind each one as CSV.

Usage:  python -m experiments.figures
"""

import csv
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from experiments.paths import PREDICTIONS, RESULTS, WEIGHTS
from experiments.summarise import read_predictions, set_means, summarise
from model import EDITS

FIGURES = RESULTS / "figures"
SEEDS = ("v2_seed0", "v2_seed1", "v2_seed2")
ORANGE, BLUE, GREY = "#d9661f", "#2447b0", "#8a909c"
NAMES = {"rules": "Fixed rules", "svm": "SVM", "forest": "Random forest", "v1": "CNN v1", "librosa": "CNN, librosa only",
         "mel128": "CNN, 128 Mel bands", "mel64": "CNN, 64 Mel bands", "short": "CNN, 1.5 s segments", "v2": "CNN v2"}


def save(fig: plt.Figure, name: str, rows: list[dict[str, object]]) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / f"{name}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    with (FIGURES / f"{name}.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def runs(method: str) -> list[str]:
    """The saved prediction files of a method: one, or one per seed."""
    many = sorted(p.stem for p in PREDICTIONS.glob(f"{method}_seed*.csv"))
    return many or [method]


def strength_figure() -> None:
    fig, axes = plt.subplots(2, 2, figsize=(10, 6), sharey=True)
    rows: list[dict[str, object]] = []
    for method, colour in (("v1", GREY), ("v2", ORANGE)):
        values: dict[tuple[str, str], dict[float, list[float]]] = defaultdict(lambda: defaultdict(list))
        for run in runs(method):
            for r in summarise(run):
                if r["set"] == "strength":
                    kind, amount, tool = str(r["condition"]).split()
                    values[kind, tool][float(amount)].append(float(str(r["flagged"])))
        for (kind, tool), points in values.items():
            ax = axes[("librosa", "sox").index(tool)][("time_stretch", "pitch_shift").index(kind)]
            x = sorted(points)
            mean, low, high = ([f(points[a]) for a in x] for f in (np.mean, min, max))
            ax.plot(x, mean, "o-", color=colour, label=f"CNN {method}", markersize=4)
            ax.fill_between(x, low, high, color=colour, alpha=0.2)
            rows += [{"method": method, "edit": kind, "tool": tool, "amount": a, "flagged_mean": m, "low": lo, "high": hi}
                     for a, m, lo, hi in zip(x, mean, low, high, strict=True)]
    for i, tool in enumerate(("librosa (used in training)", "SoX (never used in training)")):
        axes[i][0].set_title(f"Time-stretch, {tool}", fontsize=10)
        axes[i][1].set_title(f"Pitch shift, {tool}", fontsize=10)
        axes[i][0].set_ylabel("Share of files flagged")
    for ax in axes.flat:
        ax.axhline(0.9, color="#c9ced8", linestyle="--", linewidth=1)
        ax.set_ylim(-0.03, 1.03)
        ax.grid(alpha=0.25)
    axes[1][0].set_xlabel("Speed ratio")
    axes[1][1].set_xlabel("Semitones")
    axes[0][0].legend(loc="center right")
    fig.tight_layout()
    save(fig, "strength", rows)


def confusion_figure() -> None:
    """Files with at most one edit, all four tools: the true edit against the main answer."""
    labels = ["original", *EDITS]
    counts = np.zeros((len(labels), len(labels)))
    for run in runs("v2"):
        for r in read_predictions(run):
            if r["set"] in ("tools", "resample", "originals", "mixing") and "|" not in r["edits"]:
                counts[labels.index(r["edits"] or "original"), labels.index(r["found"].split("|")[0] or "original")] += 1
    share = counts / counts.sum(axis=1, keepdims=True)
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.imshow(share, cmap="Oranges", vmin=0, vmax=1)
    for i in range(len(labels)):
        for j in range(len(labels)):
            ax.text(j, i, f"{share[i, j]:.0%}", ha="center", va="center", color="white" if share[i, j] > 0.6 else "black")
    names = [x.replace("_", " ") for x in labels]
    ax.set_xticks(range(len(labels)), names, rotation=25)
    ax.set_yticks(range(len(labels)), names)
    ax.set_xlabel("Main answer of v2")
    ax.set_ylabel("True edit")
    rows = [{"true": t, **dict(zip(labels, map(int, row), strict=True))} for t, row in zip(labels, counts, strict=True)]
    save(fig, "confusion_v2", rows)


def method_table() -> list[dict[str, object]]:
    """Mean over the seeds, with the lowest and highest seed."""
    rows = []
    for method, name in NAMES.items():
        found = [r for r in runs(method) if (PREDICTIONS / f"{r}.csv").exists()]
        if not found:
            continue
        means = [set_means(summarise(r)) for r in found]
        for test_set in means[0]:
            for metric in ("flagged", "right_edits"):
                values = [m[test_set][metric] for m in means]
                rows.append({"method": name, "seeds": len(values), "set": test_set, "metric": metric,
                             "mean": round(float(np.mean(values)), 4), "std": round(float(np.std(values)), 4),
                             "low": round(min(values), 4), "high": round(max(values), 4)})
    return rows


def methods_figure(table: list[dict[str, object]]) -> None:
    sets = {"tools: sox": "Held-out tool\n(SoX)", "resample": "Plain speed\nchange", "combined": "Stretch and\npitch together",
            "originals": "False alarms\non originals"}
    names = list(dict.fromkeys(str(r["method"]) for r in table))
    fig, ax = plt.subplots(figsize=(11, 4.5))
    colours = plt.get_cmap("tab10")
    rows = []
    for i, name in enumerate(names):
        picked = [next(r for r in table if (r["method"], r["set"], r["metric"]) == (name, s, "flagged")) for s in sets]
        mean = np.array([float(str(r["mean"])) for r in picked])
        spread = np.abs(np.array([[float(str(r["low"])), float(str(r["high"]))] for r in picked]).T - mean)
        ax.bar(np.arange(len(sets)) + (i - len(names) / 2 + 0.5) * 0.1, mean, 0.1, yerr=spread, label=name,
               color=ORANGE if name == "CNN v2" else colours(i), error_kw={"linewidth": 0.8})
        rows += picked
    ax.set_xticks(range(len(sets)), sets.values())
    ax.set_ylabel("Share of files flagged")
    ax.set_ylim(0, 1.05)
    ax.grid(axis="y", alpha=0.25)
    ax.legend(ncol=4, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, 1.2))
    save(fig, "methods", rows)


def training_figure() -> None:
    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 3.6))
    rows: list[dict[str, object]] = []
    for i in range(len(SEEDS)):
        with (Path(WEIGHTS) / "v2" / f"seed{i}.csv").open() as f:
            log = [{"seed": i, **{k: float(v) for k, v in r.items()}} for r in csv.DictReader(f)]
        rows += log
        x = [r["epoch"] for r in log]
        for ax, key in ((left, "loss"), (right, "acc")):
            ax.plot(x, [r[f"train_{key}"] for r in log], color=GREY, alpha=0.8, label="training" if i == 0 else None)
            ax.plot(x, [r[f"val_{key}"] for r in log], color=ORANGE, alpha=0.8, label="validation" if i == 0 else None)
    left.set_ylabel("Loss")
    right.set_ylabel("Segments with every answer right")
    for ax in (left, right):
        ax.set_xlabel("Epoch")
        ax.grid(alpha=0.25)
        ax.legend()
    save(fig, "training_v2", rows)


def main() -> None:
    table = method_table()
    with (RESULTS / "methods.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, table[0].keys())
        writer.writeheader()
        writer.writerows(table)
    strength_figure()
    confusion_figure()
    methods_figure(table)
    training_figure()
    print(f"figures in {FIGURES}")


if __name__ == "__main__":
    main()
