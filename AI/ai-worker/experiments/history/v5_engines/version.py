"""v5: v3 trained on clips from two more edit engines (see engines.py and build_clips.py)."""

from experiments.history.v3_final.version import AVERAGE, EPOCHS, MAX_GRADIENT, MAX_LR, WARM_UP, build, views

TRAIN_CLIPS = "pools-v5"

__all__ = ["AVERAGE", "EPOCHS", "MAX_GRADIENT", "MAX_LR", "TRAIN_CLIPS", "WARM_UP", "build", "views"]
