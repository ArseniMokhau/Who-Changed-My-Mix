from functools import cache

import torch
import torch.nn as nn
import torchaudio

SR = 22050
SEGMENT_SEC = 3.0
SEGMENT_LEN = int(SR * SEGMENT_SEC)
CLASSES = ["original", "time_stretch", "pitch_shift"]  # v1, one class per segment
EDITS = ["time_stretch", "pitch_shift", "resample"]  # v2, one yes/no answer each


@cache
def _transforms(n_mels: int, device: torch.device) -> tuple[nn.Module, nn.Module]:
    """`n_mels` = 0 gives evenly spaced frequencies and a finer time grid, which shows blurred drum hits better."""
    if n_mels:
        spectrogram = torchaudio.transforms.MelSpectrogram(sample_rate=SR, n_fft=1024, hop_length=512, n_mels=n_mels)
    else:
        spectrogram = torchaudio.transforms.Spectrogram(n_fft=512, hop_length=128)
    return spectrogram.to(device), torchaudio.transforms.AmplitudeToDB(top_db=80).to(device)


def _decibels(wave: torch.Tensor, n_mels: int) -> torch.Tensor:
    if wave.dim() == 1:
        wave = wave.unsqueeze(0)
    spectrogram, to_db = _transforms(n_mels, wave.device)
    return to_db(spectrogram(wave).unsqueeze(1))


def _spread(x: torch.Tensor) -> torch.Tensor:
    return x.std(dim=(1, 2, 3), keepdim=True) + 1e-6


def waveform_to_features(wave: torch.Tensor, n_mels: int = 128) -> torch.Tensor:
    """v1. wave: (T,) or (B, T) mono float -> (B, 1, n_mels, frames), normalised per sample."""
    x = _decibels(wave, n_mels)
    return (x - x.mean(dim=(1, 2, 3), keepdim=True)) / _spread(x)


def waveform_to_views(wave: torch.Tensor, n_mels: int = 0) -> torch.Tensor:
    """v2. (B, T) -> (B, 2, frequencies, frames): the normal picture, and one without the song's own tone colour."""
    x = _decibels(wave, n_mels)
    normal = (x - x.mean(dim=(1, 2, 3), keepdim=True)) / _spread(x)
    changes = x - x.mean(dim=3, keepdim=True)  # each frequency minus its own average over time
    return torch.cat([normal, changes / _spread(changes)], dim=1)


def _block(cin, cout):
    return nn.Sequential(
        nn.Conv2d(cin, cout, 3, padding=1),
        nn.BatchNorm2d(cout),
        nn.ReLU(inplace=True),
        nn.Conv2d(cout, cout, 3, padding=1),
        nn.BatchNorm2d(cout),
        nn.ReLU(inplace=True),
        nn.MaxPool2d(2),
    )


class MixAuditorModel(nn.Module):
    """v1."""

    def __init__(self, n_classes: int = len(CLASSES)):
        super().__init__()
        self.features = nn.Sequential(_block(1, 16), _block(16, 32), _block(32, 64), _block(64, 128))
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.head = nn.Sequential(nn.Dropout(0.3), nn.Linear(128, n_classes))

    def forward(self, x):  # x: (B, 1, n_mels, frames) -> logits
        return self.head(self.pool(self.features(x)).flatten(1))


class MixAuditorModelV2(nn.Module):
    """Two views in, one answer per edit out. The first layer halves the picture, which keeps training fast."""

    def __init__(self, n_edits: int = len(EDITS)):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(2, 24, 5, stride=2, padding=2), nn.BatchNorm2d(24), nn.ReLU(inplace=True),
            _block(24, 32), _block(32, 64), _block(64, 128), _block(128, 128))
        self.head = nn.Sequential(nn.Dropout(0.3), nn.Linear(128, n_edits))

    def forward(self, x):  # x: (B, 2, frequencies, frames) -> logits
        return self.head(self.features(x).mean(dim=(2, 3)))
