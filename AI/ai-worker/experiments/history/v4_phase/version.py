"""v4: v3 with two phase pictures (see phase.py) next to the two normal ones."""

import torch
from torch import nn

from experiments.history.v3_final.version import AVERAGE, EPOCHS, MAX_GRADIENT, MAX_LR, TRAIN_CLIPS, WARM_UP
from experiments.history.v3c_pitch.version import PitchNetwork, pitch_view
from experiments.history.v4_phase.phase import phase_views
from model import waveform_to_views

__all__ = ["AVERAGE", "EPOCHS", "MAX_GRADIENT", "MAX_LR", "TRAIN_CLIPS", "WARM_UP", "build", "views"]


def views(wave: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    return torch.cat([waveform_to_views(wave), phase_views(wave)], dim=1), pitch_view(wave)


def build() -> nn.Module:
    model = PitchNetwork()
    model.features[0] = nn.Conv2d(4, 24, 5, stride=2, padding=2)  # four pictures instead of two
    return model
