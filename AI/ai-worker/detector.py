"""Loads a trained checkpoint and scores audio. Used by the worker and by the experiments, for v1 and v2."""

from pathlib import Path

import numpy as np
import torch

from model import CLASSES, SR, MixAuditorModel, MixAuditorModelV2, waveform_to_features, waveform_to_views

MAX_SEGMENTS = 20
THRESHOLD = 0.5


def segment_starts(length: int, segment_len: int) -> np.ndarray:
    """Evenly spaced windows across the whole track."""
    n = min(MAX_SEGMENTS, max(1, length // segment_len))
    return np.linspace(0, length - segment_len, n).astype(int)


def calibrate(logits: np.ndarray, thresholds: np.ndarray) -> np.ndarray:
    """Probabilities moved so that each class's own threshold lands on 0.5."""
    return 1 / (1 + np.exp(-(logits - np.log(thresholds / (1 - thresholds)))))


class Detector:
    """v1 checkpoints hold one class per segment, v2 checkpoints one yes/no answer per edit type."""

    def __init__(self, weights: Path, device: str = "cpu") -> None:
        ckpt = torch.load(weights, map_location=device)
        self.weights = weights
        self.classes: list[str] = ckpt.get("classes", CLASSES)
        self.multi_label: bool = ckpt.get("multi_label", False)
        self.thresholds = np.array(ckpt.get("thresholds", []))
        self.n_mels: int = ckpt.get("n_mels", 128)
        self.to_features = waveform_to_views if self.multi_label else waveform_to_features
        self.segment_len = int(SR * ckpt.get("segment_sec", 3.0))
        self.device = device
        model = MixAuditorModelV2(len(self.classes) - 1) if self.multi_label else MixAuditorModel(len(self.classes))
        self.model = model.to(device)
        self.model.load_state_dict(ckpt["state_dict"])
        self.model.eval()

    def segment_probs(self, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """`y` is mono at the model's rate. Returns the starts and one row per segment, `original` first."""
        if len(y) < self.segment_len:
            y = np.pad(y, (0, self.segment_len - len(y)))
        starts = segment_starts(len(y), self.segment_len)
        batch = np.stack([y[s:s + self.segment_len] for s in starts]).astype(np.float32)
        with torch.no_grad():
            features = self.to_features(torch.from_numpy(batch).to(self.device), self.n_mels)
            logits = self.model(features).cpu()
        if not self.multi_label:
            return starts, torch.softmax(logits, dim=1).numpy()
        edits = calibrate(logits.numpy(), self.thresholds)
        return starts, np.column_stack([1 - edits.max(axis=1), edits])
