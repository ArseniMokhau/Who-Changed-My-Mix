"""Decodes the MUSDB18 mixtures to 44.1 kHz mono WAV.

Usage:  python prepare_musdb.py path/to/musdb18 path/to/sources
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def decode(source: Path, out: Path) -> None:
    if out.exists():
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    # MUSDB18 (.stem.mp4): stream 0 is the mixture. MUSDB18-HQ has a plain mixture.wav.
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(source),
                    "-map", "0:a:0", "-ac", "1", "-ar", "44100", str(out)], check=True)


def main() -> None:
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    jobs = []
    for split in ("train", "test"):
        for f in sorted((src / split).glob("*.stem.mp4")):
            jobs.append((f, dst / split / (f.name.removesuffix(".stem.mp4") + ".wav")))
        for f in sorted((src / split).glob("*/mixture.wav")):
            jobs.append((f, dst / split / (f.parent.name + ".wav")))
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda job: decode(*job), jobs))
    print(f"{len(jobs)} songs ready in {dst}")


if __name__ == "__main__":
    main()
