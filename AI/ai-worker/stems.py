"""Splits a mix into drums, bass, vocals and the rest with Hybrid Demucs, a trained separation model.

It comes with torchaudio and was trained on the training songs of MUSDB18 only, so our test songs are new to it.
The weights (320 MB) are downloaded on first use. A whole report on two
versions of 40 s takes about 15 s on a laptop CPU."""

from functools import cache

import numpy as np
import torch
import torchaudio

SEPARATION_SR = 44100
STEMS = ("drums", "bass", "other", "vocals")
CHUNK_SEC, OVERLAP_SEC = 20, 2


@cache
def _separator(device: str) -> torch.nn.Module:
    return torchaudio.pipelines.HDEMUCS_HIGH_MUSDB.get_model().to(device).eval()


def separate(y: np.ndarray, device: str | None = None) -> dict[str, np.ndarray]:
    """`y` is mono at 44.1 kHz. Long songs are done in parts that fade into each other."""
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    model = _separator(device)
    mean, spread = float(y.mean()), float(y.std()) + 1e-9
    size, overlap = CHUNK_SEC * SEPARATION_SR, OVERLAP_SEC * SEPARATION_SR
    out = np.zeros((len(STEMS), len(y)), dtype=np.float32)
    weight = np.zeros(len(y), dtype=np.float32)
    fade = np.minimum(np.arange(1, size + 1), np.arange(size, 0, -1)).clip(max=overlap).astype(np.float32) / overlap
    for start in range(0, max(1, len(y) - overlap), size - overlap):
        part = (y[start:start + size] - mean) / spread
        padded = np.pad(part, (0, size - len(part))).astype(np.float32)
        with torch.inference_mode():
            parts = model(torch.from_numpy(padded).to(device).expand(1, 2, -1))[0].mean(dim=1).cpu().numpy()
        out[:, start:start + size] += parts[:, :len(part)] * fade[:len(part)]
        weight[start:start + size] += fade[:len(part)]
    out = out / np.maximum(weight, 1e-9) * spread
    return dict(zip(STEMS, out, strict=True))
