"""Checks whether a mix really contains a stem.

Usage:  python find_stem.py mix.wav drums.wav bass.wav ...

If the stem was mixed in, both files move together at one certain time offset, also after an equaliser or
compressor. Cross-correlation with equal weight for every frequency (GCC-PHAT) shows this as one sharp peak.
It does not work once the tempo or pitch of the mix was changed."""

import argparse
import json
from dataclasses import asdict, dataclass

import numpy as np
from scipy.fft import irfft, next_fast_len, rfft

from compare import SR, load

NEEDED = 20.0  # how far the peak has to stand above the rest; see EXPERIMENTS.md


@dataclass(frozen=True)
class StemCheck:
    contained: bool
    offset_sec: float  # where the stem starts in the mix
    strength: float  # height of the peak in standard deviations of the rest


def find_stem(mix: np.ndarray, stem: np.ndarray) -> StemCheck:
    n = next_fast_len(len(mix) + len(stem), real=True)
    together = rfft(mix, n) * np.conj(rfft(stem, n))
    size = np.abs(together)
    if not size.any():
        return StemCheck(False, 0.0, 0.0)
    # frequencies in which one of the files is silent say nothing
    match = irfft(np.where(size > 1e-6 * size.max(), together / (size + 1e-30), 0), n)
    top = int(np.abs(match).argmax())
    strength = float(np.abs(match[top]) / (match.std() + 1e-30))
    return StemCheck(strength > NEEDED, round((top if top < len(mix) else top - n) / SR, 3), round(strength, 1))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mix")
    ap.add_argument("stems", nargs="+")
    a = ap.parse_args()
    mix = load(a.mix)
    print(json.dumps({path: asdict(find_stem(mix, load(path))) for path in a.stems}, indent=2))


if __name__ == "__main__":
    main()
