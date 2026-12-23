"""v3a: v2's network and training, only the clips are new (audiotsm, five resamplers, strong echoes)."""

from torch import nn

from model import MixAuditorModelV2, waveform_to_views

TRAIN_CLIPS = "pools-v3"
EPOCHS = 8
MAX_LR, WARM_UP = 2e-3, 0.3
MAX_GRADIENT = float("inf")
AVERAGE = None  # keep the trained weights, not an average of the recent ones


def views(wave):
    return (waveform_to_views(wave),)


def build() -> nn.Module:
    return MixAuditorModelV2()
