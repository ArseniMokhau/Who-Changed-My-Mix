"""v3d: v3c trained twice as long, with a faster average (v3b and v3c showed that 0.998 lags behind).

The longer training did not help: after epoch 9 the model starts to memorise the 81 training songs. This run kept the
last epoch; since then `lab.py` keeps the best one."""

from experiments.history.v3c_pitch.version import MAX_GRADIENT, MAX_LR, TRAIN_CLIPS, WARM_UP, build, views

EPOCHS = 16
AVERAGE = 0.99

__all__ = ["AVERAGE", "EPOCHS", "MAX_GRADIENT", "MAX_LR", "TRAIN_CLIPS", "WARM_UP", "build", "views"]
