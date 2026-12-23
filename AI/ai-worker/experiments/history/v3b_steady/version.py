"""v3b: v3a with a steadier training. Half the learning rate, a shorter warm-up, no huge single steps, and the kept
weights are a slow average of the trained ones."""

from experiments.history.v3a_clips.version import EPOCHS, TRAIN_CLIPS, build, views

MAX_LR, WARM_UP = 1e-3, 0.1
MAX_GRADIENT = 1.0
AVERAGE = 0.998  # how slowly the average follows the trained weights; this turned out too slow

__all__ = ["AVERAGE", "EPOCHS", "MAX_GRADIENT", "MAX_LR", "TRAIN_CLIPS", "WARM_UP", "build", "views"]
