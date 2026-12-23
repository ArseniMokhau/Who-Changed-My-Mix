"""Usage:  python train.py --pools path/to/pools --seed 0 --out weights/v2/seed0.pt"""
import argparse
import csv
import os
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from dataset import Pool
from model import EDITS, SR, MixAuditorModelV2, waveform_to_views

MAX_FALSE_ALARMS = 0.01  # share of unedited validation segments that may be flagged


def choose_thresholds(probs: np.ndarray, max_false_alarms: float = MAX_FALSE_ALARMS) -> np.ndarray:
    """One threshold per edit. `probs` are the answers for unedited segments: (segments, edits).

    Every edit gets the same share of false alarms, as large as possible while
    at most `max_false_alarms` of the segments are flagged by any edit."""
    ranked = np.sort(probs, axis=0)[::-1]
    best = ranked[0]
    for allowed in range(1, len(probs)):
        thresholds = ranked[allowed]
        if (probs > thresholds).any(axis=1).mean() > max_false_alarms:
            break
        best = thresholds
    return np.clip(best, 1e-6, 1 - 1e-6)


def hide_parts(x: torch.Tensor, rng: torch.Generator) -> torch.Tensor:
    """Blanks two random frequency bands and two random moments, so the model cannot rely on one spot."""
    for axis, largest in ((2, x.shape[2] // 6), (3, x.shape[3] // 8)):
        for _ in range(2):
            width = int(torch.randint(1, largest, (1,), generator=rng))
            start = int(torch.randint(0, x.shape[axis] - width, (1,), generator=rng))
            x.narrow(axis, start, width).zero_()
    return x


def run_epoch(model, batches, n_mels, opt=None, sched=None, rng=None):
    train = opt is not None
    model.train(train)
    loss_fn = nn.BCEWithLogitsLoss()
    total, correct, loss_sum = 0, 0, 0.0
    with torch.set_grad_enabled(train):
        for x, y in batches:
            features = waveform_to_views(x, n_mels)
            if train:
                features = hide_parts(features, rng)
            with torch.autocast(x.device.type, dtype=torch.bfloat16):  # twice as fast on the GPU
                logits = model(features)
            loss = loss_fn(logits.float(), y)
            if train:
                opt.zero_grad()
                loss.backward()
                opt.step()
                sched.step()
            total += len(y)
            correct += ((logits > 0) == (y > 0.5)).all(dim=1).sum().item()  # every answer right
            loss_sum += loss.item() * len(y)
    return loss_sum / total, correct / total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pools", required=True, type=Path)
    ap.add_argument("--train-pool", default="train")
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--batch", type=int, default=128)
    ap.add_argument("--n-mels", type=int, default=0, help="0: evenly spaced frequencies")
    ap.add_argument("--segment-sec", type=float, default=3.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()

    # the same seed gives the same model, also on a GPU
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    torch.manual_seed(a.seed)
    rng = torch.Generator().manual_seed(a.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    segment_len = int(SR * a.segment_sec)
    train, val = Pool(a.pools, a.train_pool), Pool(a.pools, "val")
    print(f"{len(train.y)} training and {len(val.y)} validation clips, device={device}", flush=True)

    model = MixAuditorModelV2().to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=1e-2)
    # the learning rate rises for the first third of the training, then falls to almost zero
    batches = a.epochs * -(-len(train.y) // a.batch)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, total_steps=batches)

    a.out.parent.mkdir(parents=True, exist_ok=True)
    log = a.out.with_suffix(".csv")
    with log.open("w", newline="") as f:
        csv.writer(f).writerow(["epoch", "train_loss", "train_acc", "val_loss", "val_acc"])
    best, best_state = float("inf"), None
    for ep in range(1, a.epochs + 1):
        tl, ta = run_epoch(model, train.batches(a.batch, segment_len, device, rng), a.n_mels, opt, sched, rng)
        vl, va = run_epoch(model, val.batches(a.batch, segment_len, device), a.n_mels)
        print(f"epoch {ep:02d} | train loss {tl:.3f} acc {ta:.3f} | val loss {vl:.3f} acc {va:.3f}", flush=True)
        with log.open("a", newline="") as f:
            csv.writer(f).writerow([ep, tl, ta, vl, va])
        if vl < best:
            best = vl
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        clean = torch.cat([torch.sigmoid(model(waveform_to_views(x, a.n_mels))).cpu()
                           for x, _ in Pool(a.pools, "calibration").batches(a.batch, segment_len, device)])
    thresholds = choose_thresholds(clean.double().numpy())
    torch.save({"state_dict": best_state, "classes": ["original", *EDITS], "multi_label": True,
                "thresholds": thresholds.tolist(), "n_mels": a.n_mels, "segment_sec": a.segment_sec,
                "seed": a.seed, "train_pool": a.train_pool, "epochs": a.epochs, "val_loss": best}, a.out)
    print("thresholds " + ", ".join(f"{e} {t:.3f}" for e, t in zip(EDITS, thresholds, strict=True)))


if __name__ == "__main__":
    main()
