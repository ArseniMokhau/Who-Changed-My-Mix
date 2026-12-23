"""v3: the parts that helped. New clips, half the learning rate with a fast average of the weights, and the pitch picture.
Eight epochs, because v3d showed that sixteen are worse."""

from experiments.history.v3c_pitch.version import EPOCHS, MAX_GRADIENT, MAX_LR, TRAIN_CLIPS, WARM_UP, build, views
from experiments.history.v3d_long.version import AVERAGE

__all__ = ["AVERAGE", "EPOCHS", "MAX_GRADIENT", "MAX_LR", "TRAIN_CLIPS", "WARM_UP", "build", "views"]
