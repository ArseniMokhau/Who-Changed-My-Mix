"""v3: v3c trained twice as long, with a faster average (v3b and v3c showed that 0.998 lags behind)."""

from experiments.history.v3c_pitch.version import MAX_GRADIENT, MAX_LR, TRAIN_CLIPS, WARM_UP, build, views

EPOCHS = 16
AVERAGE = 0.99

__all__ = ["AVERAGE", "EPOCHS", "MAX_GRADIENT", "MAX_LR", "TRAIN_CLIPS", "WARM_UP", "build", "views"]
