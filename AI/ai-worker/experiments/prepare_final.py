"""Draws the songs of the final test set from the RWC Music Database and decodes them to 44.1 kHz mono WAV.

Usage:  python -m experiments.prepare_final path/to/RWC-P.zip path/to/RWC-G.zip

RWC (Goto et al., 2002 and 2003, https://zenodo.org/records/18656623) is CC BY-NC 4.0 and shares no songs with MUSDB18."""

import random
import sys
import tempfile
import zipfile
from pathlib import Path

from experiments.build_testsets import FINAL, SEED
from prepare_musdb import decode

SONGS_PER_ARCHIVE = 50


def main() -> None:
    for archive in map(Path, sys.argv[1:]):
        with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory(dir=archive.parent) as folder:
            names = sorted(n for n in z.namelist() if n.lower().endswith(".wav"))
            for name in random.Random(f"{SEED}:{archive.stem}").sample(names, SONGS_PER_ARCHIVE):
                decode(Path(z.extract(name, folder)), FINAL.songs / Path(name).name)
        print(f"{archive.stem}: {SONGS_PER_ARCHIVE} of {len(names)} songs ready in {FINAL.songs}")


if __name__ == "__main__":
    main()
