"""v3 without audiotsm in its clips (see build_clips.py), to see how much of the gain on SoX comes from a similar method.

SoX, audiotsm and ffmpeg's `atempo` all overlap short pieces of sound. ffmpeg stays, because v2 had it too."""

from experiments.history.v3.version import AVERAGE, EPOCHS, MAX_GRADIENT, MAX_LR, WARM_UP, build, views

TRAIN_CLIPS = "pools-v3-without-audiotsm"

__all__ = ["AVERAGE", "EPOCHS", "MAX_GRADIENT", "MAX_LR", "TRAIN_CLIPS", "WARM_UP", "build", "views"]
