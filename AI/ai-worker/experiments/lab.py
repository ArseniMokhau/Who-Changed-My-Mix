"""Trains and tests one version from `experiments/history`, so that every idea is measured in the same way.

Usage:  python -m experiments.lab v4_phase --seed 0          train, then answer the validation clips
        python -m experiments.lab v4_phase --seed 0 --check  only answer the validation clips again
        python -m experiments.lab v4_phase --seed 0 --test   answer the development test files
        python -m experiments.lab v3 --seed 0 --export       write weights the worker and `evaluate.py` can load

A version is a folder with a `version.py`: its settings, its input pictures (`views`) and its network (`build`).
The results go next to that file. Only validation songs are used to compare versions; the test files come afterwards."""

import argparse
import csv
import importlib
import json
import os
import time
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import numpy as np
import torch
from torch import nn

from dataset import Pool
from detector import calibrate, segment_starts
from experiments.evaluate import test_audio, write_predictions
from experiments.paths import DATA, V3_POOLS, WEIGHTS, WORKER
from model import EDITS, SEGMENT_LEN, SEGMENT_SEC, MixAuditorModelV3
from train import choose_thresholds, hide_parts

HISTORY = WORKER / "experiments" / "history"
CHECKS = V3_POOLS  # every version answers the same validation clips
CHECK_SETS = {"val": "", "rooms": "church: ", "unseen": "unseen tool: ", "whole": "whole semitones: "}  # pool, and how its rows are named
CLIPS_PER_EXCERPT = 3
BATCH = 128


def answers(version: ModuleType, model: nn.Module, waves: Iterator[torch.Tensor]) -> np.ndarray:
    model.eval()
    with torch.no_grad():
        return torch.cat([model(*version.views(w)).float().cpu() for w in waves]).double().numpy()


def pool_answers(version: ModuleType, model: nn.Module, pool: Pool) -> np.ndarray:
    return answers(version, model, (x for x, _ in pool.batches(BATCH, SEGMENT_LEN, "cuda")))


def train(version: ModuleType, seed: int, folder: Path) -> nn.Module:
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"  # the same seed gives the same model, also on a GPU
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(seed)
    rng = torch.Generator().manual_seed(seed)
    clips, val = Pool(DATA / version.TRAIN_CLIPS, "train"), Pool(CHECKS, "val")
    model = version.build().to("cuda")
    opt = torch.optim.AdamW(model.parameters(), lr=version.MAX_LR, weight_decay=1e-2)
    steps = version.EPOCHS * -(-len(clips.y) // BATCH)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, version.MAX_LR, total_steps=steps, pct_start=version.WARM_UP)
    average = torch.optim.swa_utils.AveragedModel(
        model, multi_avg_fn=torch.optim.swa_utils.get_ema_multi_avg_fn(version.AVERAGE or 0.0), use_buffers=True)
    kept = average.module if version.AVERAGE else model
    loss_fn = nn.BCEWithLogitsLoss()
    best, best_state = float("inf"), None
    with (folder / f"training_seed{seed}.csv").open("w", newline="") as f:
        log = csv.writer(f)
        log.writerow(["epoch", "train_loss", "val_loss", "val_loss_without_averaging", "seconds"])
        for epoch in range(1, version.EPOCHS + 1):
            start, total = time.monotonic(), 0.0
            model.train()
            for x, y in clips.batches(BATCH, SEGMENT_LEN, "cuda", rng):
                first, *rest = version.views(x)
                with torch.autocast("cuda", dtype=torch.bfloat16):
                    logits = model(hide_parts(first, rng), *rest)
                loss = loss_fn(logits.float(), y)
                opt.zero_grad()
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(), version.MAX_GRADIENT)
                opt.step()
                sched.step()
                average.update_parameters(model)
                total += loss.item() * len(y)
            val_loss, plain = (loss_fn(torch.tensor(pool_answers(version, m, val)), val.y.double()).item() for m in (kept, model))
            row = [epoch, total / len(clips.y), val_loss, plain, time.monotonic() - start]
            log.writerow([round(v, 4) for v in row])
            f.flush()
            if val_loss < best:
                best, best_state = val_loss, {k: v.detach().clone() for k, v in kept.state_dict().items()}
            print("epoch {:02d} | train {:.3f} | val {:.3f} | without averaging {:.3f} | {:.0f} s".format(*row), flush=True)
    kept.load_state_dict(best_state)
    return kept


def excerpt_flags(probs: np.ndarray) -> np.ndarray:
    """An excerpt gets the mean of its clips, as a file gets the mean of its segments: (excerpts, edits)."""
    return probs.reshape(-1, CLIPS_PER_EXCERPT, len(EDITS)).mean(axis=1) > 0.5


def excerpt_steps(pools: Path, name: str) -> list[list[dict[str, object]]]:
    with (pools / f"{name}.csv").open(encoding="utf-8") as f:
        steps = [json.loads(row["steps"]) for row in csv.DictReader(f)][::CLIPS_PER_EXCERPT]
    return [[s for s in kinds if s["kind"] in EDITS] for kinds in steps]


def validation_rows(flags: dict[str, np.ndarray], pools: Path) -> list[dict[str, object]]:
    """Share of excerpts flagged, and with exactly the right edits, for each edit and tool."""
    groups: dict[str, list[tuple[bool, bool]]] = defaultdict(list)
    for name, prefix in CHECK_SETS.items():
        for found, edits in zip(flags[name], excerpt_steps(pools, name), strict=True):
            kinds = [str(e["kind"]) for e in edits]
            result = bool(found.any()), bool((found == [e in kinds for e in EDITS]).all())
            groups[prefix + ("edited" if edits else "unedited")].append(result)
            if edits and not prefix:
                groups["stretch and pitch" if len(edits) > 1 else f"{kinds[0]}, {edits[0]['tool']}"].append(result)
                if len(edits) == 1:
                    groups[f"{kinds[0]}, all tools"].append(result)
    return [{"group": name, "excerpts": len(r), "flagged": round(float(np.mean([a for a, _ in r])), 4),
             "right_edits": round(float(np.mean([b for _, b in r])), 4)} for name, r in sorted(groups.items())]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("version")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--export", action="store_true", help="only for v3 and versions with the same network")
    a = ap.parse_args()
    version = importlib.import_module(f"experiments.history.{a.version}.version")
    folder = HISTORY / a.version
    weights = WEIGHTS / a.version / f"seed{a.seed}.pt"
    if a.export:
        saved = torch.load(weights, map_location="cpu")
        MixAuditorModelV3().load_state_dict(saved["state_dict"])  # another network would fail here
        out = WEIGHTS / a.version / f"worker_seed{a.seed}.pt"
        torch.save(saved | {"classes": ["original", *EDITS], "multi_label": True, "pitch_view": True, "n_mels": 0,
                            "segment_sec": SEGMENT_SEC, "seed": a.seed, "epochs": version.EPOCHS,
                            "train_pool": version.TRAIN_CLIPS}, out)
        print(out)
        return
    if a.test or a.check:
        saved = torch.load(weights, map_location="cuda")
        model = version.build().to("cuda")
        model.load_state_dict(saved["state_dict"])
    else:
        model = train(version, a.seed, folder)
    if a.test:
        thresholds = np.array(saved["thresholds"])

        def file_probs(y: np.ndarray) -> np.ndarray:
            y = np.pad(y, (0, max(0, SEGMENT_LEN - len(y))))
            batch = np.stack([y[s:s + SEGMENT_LEN] for s in segment_starts(len(y), SEGMENT_LEN)]).astype(np.float32)
            edits = calibrate(answers(version, model, iter([torch.from_numpy(batch).to("cuda")])), thresholds)
            return np.column_stack([1 - edits.max(axis=1), edits])

        write_predictions(f"{a.version}_seed{a.seed}", ["original", *EDITS], map(file_probs, test_audio()), multi_label=True)
        return
    clean = pool_answers(version, model, Pool(CHECKS, "calibration"))
    thresholds = choose_thresholds(1 / (1 + np.exp(-clean)))
    if not a.check:
        weights.parent.mkdir(parents=True, exist_ok=True)
        torch.save({"state_dict": model.state_dict(), "thresholds": thresholds.tolist()}, weights)
    flags = {n: excerpt_flags(calibrate(pool_answers(version, model, Pool(CHECKS, n)), thresholds)) for n in CHECK_SETS}
    rows = validation_rows(flags, CHECKS)
    with (folder / f"validation_seed{a.seed}.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    for r in rows:
        print(f"{r['group']!s:32s}{r['excerpts']:5} | flagged {r['flagged']:6.1%} | right edits {r['right_edits']:6.1%}")


if __name__ == "__main__":
    main()
