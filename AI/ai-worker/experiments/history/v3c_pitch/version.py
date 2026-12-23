"""v3c: v3b with a third picture made for pitch: 36 steps per octave, so a third of a semitone is visible.

The normal picture has evenly spaced frequencies 43 Hz apart, which is wider than several semitones in the bass.
The new one uses a window eight times longer and shows the harmonics of 220 to 7040 Hz. It has its own small network."""

from functools import cache

import torch
import torchaudio
from torch import nn

from experiments.history.v3b_steady.version import AVERAGE, EPOCHS, MAX_GRADIENT, MAX_LR, TRAIN_CLIPS, WARM_UP
from model import EDITS, SR, MixAuditorModelV2, _block, waveform_to_views

N_FFT, HOP = 4096, 1024
LOWEST_HZ, OCTAVES, STEPS = 220.0, 5, 36

__all__ = ["AVERAGE", "EPOCHS", "MAX_GRADIENT", "MAX_LR", "TRAIN_CLIPS", "WARM_UP", "build", "views"]


@cache
def _tools(device: torch.device) -> tuple[nn.Module, nn.Module, torch.Tensor]:
    centres = LOWEST_HZ * 2 ** (torch.arange(-1, STEPS * OCTAVES + 1) / STEPS)
    hz = torch.linspace(0, SR / 2, N_FFT // 2 + 1)[:, None]
    low, middle, high = centres[:-2], centres[1:-1], centres[2:]
    bank = torch.minimum((hz - low) / (middle - low), (high - hz) / (high - middle)).clamp(min=0)
    return (torchaudio.transforms.Spectrogram(n_fft=N_FFT, hop_length=HOP).to(device),
            torchaudio.transforms.AmplitudeToDB(top_db=80).to(device), (bank / (bank.sum(0) + 1e-9)).to(device))


def pitch_view(wave: torch.Tensor) -> torch.Tensor:
    """(B, T) -> (B, 1, 180, frames)"""
    spectrogram, to_db, bank = _tools(wave.device)
    x = to_db((spectrogram(wave).transpose(1, 2) @ bank).transpose(1, 2)[:, None])
    x = x - x.mean(dim=2, keepdim=True)
    return x / (x.std(dim=(1, 2, 3), keepdim=True) + 1e-6)


def views(wave: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    return waveform_to_views(wave), pitch_view(wave)


class PitchNetwork(MixAuditorModelV2):
    def __init__(self) -> None:
        super().__init__()
        self.pitch = nn.Sequential(_block(1, 24), _block(24, 48), _block(48, 64))
        self.head = nn.Sequential(nn.Dropout(0.3), nn.Linear(128 + 64, len(EDITS)))

    def forward(self, x: torch.Tensor, pitch: torch.Tensor) -> torch.Tensor:
        return self.head(torch.cat([self.features(x).mean(dim=(2, 3)), self.pitch(pitch).mean(dim=(2, 3))], dim=1))


def build() -> nn.Module:
    return PitchNetwork()
