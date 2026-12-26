"""Where the experiments keep their files. Audio and weights stay outside Git."""

import os
from pathlib import Path

WORKER = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("MIXAUDITOR_DATA", "D:/WCMM/Training data/mixauditor"))
SOURCES = DATA / "sources"  # 44.1 kHz mono WAV, in train/ and test/
TESTSETS = DATA / "testsets"
POOLS = DATA / "pools"
V3_POOLS = DATA / "pools-v3"
ROOMS = DATA / "rooms" / "Audio"
ECHOES = DATA / "echoes"
FINAL_DATA = DATA / "final"
HISTORIES = DATA / "histories"  # version histories with known changes
RESULTS = WORKER / "experiments" / "results"
PREDICTIONS = RESULTS / "predictions"
FINAL_PREDICTIONS = RESULTS / "final"
WEIGHTS = WORKER / "weights"
V1_WEIGHTS = WEIGHTS / "v1" / "mixauditor.pt"
JOBS = int(os.environ.get("MIXAUDITOR_JOBS") or max(1, (os.cpu_count() or 2) * 5 // 8))  # fewer if memory is short
