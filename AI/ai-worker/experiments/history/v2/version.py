"""v2, the reference. It was trained by `train.py` on `pools`; `lab.py --check` only asks it the same questions as the others."""

from experiments.history.v3a_clips.version import build, views

__all__ = ["build", "views"]
