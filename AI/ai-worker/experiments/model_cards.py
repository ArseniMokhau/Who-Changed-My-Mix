"""Writes model_card.json for v1, v2 and v3 from the checkpoints, the training clips and the saved results.

Usage:  python -m experiments.model_cards
"""

import csv
import hashlib
import json
from pathlib import Path

import torch

from dataset import MAX_RATIO, MAX_STEPS, REVERB_SHARE, artist
from detector import THRESHOLD
from experiments.paths import POOLS, RESULTS, V1_WEIGHTS, V3_POOLS, WEIGHTS, WORKER
from experiments.summarise import set_means, summarise
from model import EDITS
from settings import MODELS

LICENCE = "MUSDB18, for educational use only (DSD100, MedleyDB CC BY-NC-SA and others). https://doi.org/10.5281/zenodo.1117372"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def results(method: str) -> dict[str, dict[str, float]]:
    return {name: {k: round(v, 4) for k, v in m.items()} for name, m in set_means(summarise(method)).items()}


def pool_songs(pools: Path, name: str) -> list[str]:
    with (pools / f"{name}.csv").open(encoding="utf-8") as f:
        return sorted({row["song"] for row in csv.DictReader(f)})


def pool_tools(pools: Path) -> list[str]:
    """Read from the clips, because the tools for new clips have changed since v2."""
    with (pools / "train.csv").open(encoding="utf-8") as f:
        return sorted({s["tool"] for row in csv.DictReader(f) for s in json.loads(row["steps"]) if s["kind"] in EDITS})


def final_results(method: str) -> dict[str, dict[str, float]]:
    """Means over the seeds on the final test set."""
    out: dict[str, dict[str, float]] = {}
    with (RESULTS / "final_summary.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["method"] == method:
                out.setdefault(row["group"], {})[row["measure"]] = float(row["value"])
    return out


def v1_card() -> dict[str, object]:
    return {
        "model": "v1", "weights": V1_WEIGHTS.name, "sha256": sha256(V1_WEIGHTS), "classes": ["original", "time_stretch", "pitch_shift"],
        "output": "one class per 3 s segment (softmax)", "threshold": THRESHOLD, "threshold_rule": "never tuned",
        "training_data": {"source": LICENCE, "songs": 85, "validation_songs": 15,
                          "note": "Split by song only. The settings are the defaults of train.py; the run itself was not logged."},
        "edits": {"tools": ["librosa"], "stretch_rate": [0.75, 1.3], "pitch_semitones": [-4, 4]},
        "results": results("v1"),
        "final_test": final_results("v1"),
    }


def cnn_card(name: str, pools: Path, seeds: str, ignored: str) -> dict[str, object]:
    weights = MODELS[name]
    ckpt = torch.load(weights, map_location="cpu")
    songs = pool_songs(pools, "train")
    return {
        "model": name, "weights": weights.name, "sha256": sha256(weights), "classes": ckpt["classes"],
        "output": "one yes/no answer per edit and 3 s segment (sigmoid), moved so that every threshold is 0.5",
        "thresholds_before_calibration": dict(zip(ckpt["classes"][1:], ckpt["thresholds"], strict=True)),
        "threshold": THRESHOLD, "threshold_rule": "at most 1 % of unedited validation segments flagged",
        "training_data": {"source": LICENCE, "songs": len(songs), "artists": len({artist(s) for s in songs}),
                          "validation_songs": len(pool_songs(pools, "val")), "note": "Split by artist."},
        "edits": {"tools": pool_tools(pools), "never_in_training": ["sox", "audacity"],
                  "speed_ratio": [round(1 / MAX_RATIO, 3), MAX_RATIO], "pitch_semitones": [-MAX_STEPS, MAX_STEPS]},
        "ignored_on_purpose": f"{ignored} ({REVERB_SHARE:.0%} of clips, edited or not), EQ, compression, MP3",
        "training": {k: ckpt[k] for k in ("seed", "epochs", "train_pool", "n_mels", "segment_sec", "val_loss") if k in ckpt},
        "all_seeds": {p.name: sha256(p) for p in sorted((WEIGHTS / name).glob(seeds))},
        "results": results(f"{name}_seed{ckpt['seed']}"),
        "results_of_all_seeds": (RESULTS / "development.csv").relative_to(WORKER).as_posix(),
        "final_test": final_results(name),
    }


def main() -> None:
    cards = {"v1": v1_card(), "v2": cnn_card("v2", POOLS, "seed*.pt", "reverb"),
             "v3": cnn_card("v3", V3_POOLS, "worker_seed*.pt", "reverb and strong echoes")}
    for name, card in cards.items():
        out = WORKER / "model_cards" / name / "model_card.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(card, indent=2) + "\n", encoding="utf-8")
        print(out)


if __name__ == "__main__":
    main()
