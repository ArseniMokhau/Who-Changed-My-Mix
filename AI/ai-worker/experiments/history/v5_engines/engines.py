"""v5's own idea: two more edit engines in training, so that the model meets more ways of doing the same edit.

Signalsmith Stretch works on the spectrum, like librosa, but keeps the phases of loud peaks together (python-stretch).
Rubber Band's older engine R2, used in many editors, treats drum hits separately (pylibrb; pedalboard has the newer R3)."""

import numpy as np
from pylibrb import Option, RubberBandStretcher
from python_stretch.Signalsmith import Stretch

from edits import EXTRA_TOOLS, SOURCE_SR, TRAIN_TOOLS

BLOCK = 65536  # samples per call, Rubber Band takes no more than 524288


def signalsmith(y: np.ndarray, rate: float, semitones: float) -> np.ndarray:
    stretch = Stretch()
    stretch.preset(1, SOURCE_SR)
    stretch.timeFactor = rate
    stretch.setTransposeSemitones(semitones)
    return np.asarray(stretch.process(y[None]))[0]


def rubberband_r2(y: np.ndarray, rate: float, semitones: float) -> np.ndarray:
    options = Option.PROCESS_OFFLINE | Option.ENGINE_FASTER | Option.THREADING_NEVER
    stretcher = RubberBandStretcher(SOURCE_SR, 1, options, 1 / rate, 2 ** (semitones / 12))
    stretcher.set_max_process_size(BLOCK)
    blocks = [y[None, i:i + BLOCK].copy() for i in range(0, len(y), BLOCK)]
    for i, block in enumerate(blocks):
        stretcher.study(block, final=i == len(blocks) - 1)
    out = []
    for i, block in enumerate(blocks):
        stretcher.process(block, final=i == len(blocks) - 1)
        out.append(stretcher.retrieve_available())
    return np.concatenate(out, axis=1)[0]


EXTRA_TOOLS |= {"signalsmith": signalsmith, "rubberband_r2": rubberband_r2}
TOOLS = (*TRAIN_TOOLS, "signalsmith", "rubberband_r2")
