"""Lists a model's worst mistakes on the development files: the wrong ones whose score is furthest from 0.5.

Usage:  python -m experiments.errors v3_seed0        (writes results/errors_v3_seed0.csv)

Changes below 5 % speed or 1 semitone are left out (the `strength` results cover them), and each song
appears once, so that the list shows ten different problems."""

import csv
import json
import sys
from collections import Counter

import numpy as np
import soundfile as sf

from experiments.baselines import rule_features
from experiments.evaluate import read_testsets
from experiments.paths import RESULTS, TESTSETS
from experiments.summarise import read_predictions

COUNT = 10


def is_clear(steps: list[dict[str, object]]) -> bool:
    for s in steps:
        amount = s["amount"]
        if s["kind"] in ("time_stretch", "resample") and abs(np.log(float(str(amount)))) < np.log(1.05) - 1e-6:
            return False
        if s["kind"] == "pitch_shift" and abs(float(str(amount))) < 1:
            return False
    return True


def main() -> None:
    method = sys.argv[1]
    wrong = []
    for test, r in zip(read_testsets(), read_predictions(method), strict=True):
        edited, flagged = r["edits"] != "", r["found"] != ""
        if edited != flagged and is_clear(json.loads(test["steps"])):
            wrong.append((abs(float(r["score"]) - 0.5), test, r))
    wrong.sort(key=lambda w: -w[0])
    rows, songs = [], set()
    for _, test, r in wrong:
        if test["song"] in songs or len(rows) == COUNT:
            continue
        songs.add(test["song"])
        y, _ = sf.read(TESTSETS / test["file"], dtype="float32")
        blur, _ = rule_features(y)
        rows.append({"song": test["song"], "set": test["set"], "true_edit": test["condition"],
                     "prediction": r["found"] or "original", "score": r["score"],
                     "loudness_db": round(float(20 * np.log10(np.sqrt(np.mean(y**2)) + 1e-9)), 1),
                     "onset_sharpness": round(-float(blur), 1)})
    with (RESULTS / f"errors_{method}.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    missed = [test for _, test, r in wrong if r["edits"]]
    print(f"{len(wrong)} clear mistakes: {len(missed)} missed edits, {len(wrong) - len(missed)} false alarms")
    by_song = Counter(test["song"] for test in missed)
    print("most missed edits:", by_song.most_common(5), "\nfewest:", by_song.most_common()[-5:])
    for row in rows:
        print(row)


if __name__ == "__main__":
    main()
