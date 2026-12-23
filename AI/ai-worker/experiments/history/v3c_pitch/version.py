"""v3c: v3b with a third picture made for pitch: 36 steps per octave, so a third of a semitone is visible.

The normal picture has evenly spaced frequencies 43 Hz apart, which is wider than several semitones in the bass.
The new one uses a window eight times longer and shows the harmonics of 220 to 7040 Hz. It has its own small network.
Both are in `model.py` since v3 became the worker's model."""

import torch
from torch import nn

from experiments.history.v3b_steady.version import AVERAGE, EPOCHS, MAX_GRADIENT, MAX_LR, TRAIN_CLIPS, WARM_UP
from model import MixAuditorModelV3, waveform_to_pitch_view, waveform_to_views

__all__ = ["AVERAGE", "EPOCHS", "MAX_GRADIENT", "MAX_LR", "TRAIN_CLIPS", "WARM_UP", "build", "views"]


def views(wave: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    return waveform_to_views(wave), waveform_to_pitch_view(wave)


def build() -> nn.Module:
    return MixAuditorModelV3()
