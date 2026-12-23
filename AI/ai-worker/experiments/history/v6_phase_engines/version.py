"""v6: v4 and v5 together, the phase pictures trained on clips from seven engines."""

from experiments.history.v4_phase.version import AVERAGE, EPOCHS, MAX_GRADIENT, MAX_LR, WARM_UP, build, views
from experiments.history.v5_engines.version import TRAIN_CLIPS

__all__ = ["AVERAGE", "EPOCHS", "MAX_GRADIENT", "MAX_LR", "TRAIN_CLIPS", "WARM_UP", "build", "views"]
