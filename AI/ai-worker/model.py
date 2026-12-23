from functools import cache

import torch
import torch.nn as nn
import torchaudio

SR = 22050
SEGMENT_SEC = 3.0
SEGMENT_LEN = int(SR * SEGMENT_SEC)
CLASSES = ["original", "time_stretch", "pitch_shift"]  # v1, one class per segment
EDITS = ["time_stretch", "pitch_shift", "resample"]  # v2 and v3, one yes/no answer each

# v3's pitch picture
PITCH_FFT, PITCH_HOP = 4096, 1024
LOWEST_HZ, OCTAVES, STEPS = 220.0, 5, 36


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


@cache
def _pitch_transforms(device: torch.device) -> tuple[nn.Module, nn.Module, torch.Tensor]:
    centres = LOWEST_HZ * 2 ** (torch.arange(-1, STEPS * OCTAVES + 1) / STEPS)
    hz = torch.linspace(0, SR / 2, PITCH_FFT // 2 + 1)[:, None]
    low, middle, high = centres[:-2], centres[1:-1], centres[2:]
    bank = torch.minimum((hz - low) / (middle - low), (high - hz) / (high - middle)).clamp(min=0)
    return (torchaudio.transforms.Spectrogram(n_fft=PITCH_FFT, hop_length=PITCH_HOP).to(device),
            torchaudio.transforms.AmplitudeToDB(top_db=80).to(device), (bank / (bank.sum(0) + 1e-9)).to(device))


def waveform_to_pitch_view(wave: torch.Tensor) -> torch.Tensor:
    """v3. (B, T) -> (B, 1, 180, frames): 36 steps per octave from 220 Hz, so a third of a semitone is visible.

    In the normal picture the frequencies are 43 Hz apart, which is wider than several semitones in the bass."""
    spectrogram, to_db, bank = _pitch_transforms(wave.device)
    x = to_db((spectrogram(wave).transpose(1, 2) @ bank).transpose(1, 2)[:, None])
    x = x - x.mean(dim=2, keepdim=True)
    return x / (x.std(dim=(1, 2, 3), keepdim=True) + 1e-6)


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


class MixAuditorModelV3(MixAuditorModelV2):
    """v2 with a second, smaller network that looks at the pitch picture."""

    def __init__(self, n_edits: int = len(EDITS)):
        super().__init__(n_edits)
        self.pitch = nn.Sequential(_block(1, 24), _block(24, 48), _block(48, 64))
        self.head = nn.Sequential(nn.Dropout(0.3), nn.Linear(128 + 64, n_edits))

    def forward(self, x, pitch):  # x as in v2, pitch: (B, 1, 180, frames) -> logits
        return self.head(torch.cat([self.features(x).mean(dim=(2, 3)), self.pitch(pitch).mean(dim=(2, 3))], dim=1))
