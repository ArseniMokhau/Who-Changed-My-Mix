"""v3 on half of the songs. Twice the epochs, so it gets as many training steps as v3."""

from experiments.history.v3.version import AVERAGE, MAX_GRADIENT, MAX_LR, WARM_UP, build, views

TRAIN_CLIPS = "pools-half"
EPOCHS = 16

__all__ = ["AVERAGE", "EPOCHS", "MAX_GRADIENT", "MAX_LR", "TRAIN_CLIPS", "WARM_UP", "build", "views"]
