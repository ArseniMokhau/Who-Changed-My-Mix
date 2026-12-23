"""v7: v6 trained on clips where half of the pitch shifts are whole semitones (see build_clips.py)."""

from experiments.history.v6_phase_engines.version import AVERAGE, EPOCHS, MAX_GRADIENT, MAX_LR, WARM_UP, build, views

TRAIN_CLIPS = "pools-v7"

__all__ = ["AVERAGE", "EPOCHS", "MAX_GRADIENT", "MAX_LR", "TRAIN_CLIPS", "WARM_UP", "build", "views"]
