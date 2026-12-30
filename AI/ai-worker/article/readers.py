"""B5: sheets with sentences of the language model for two readers, and the score of their answers.

Usage:  python -m article.readers make
        python -m article.readers score

make   writes readers/sheet_1.csv and sheet_2.csv, the same sentences in different order, and readers/key.csv, which
       the readers should not open: it says where a sentence comes from and what our own check said about it
score  reads the filled sheets. An empty answer is left out and counted"""

import argparse
import csv
import json
import random
from collections import defaultdict
from pathlib import Path

import numpy as np

from article.common import RESULTS, SEED, drawn_again
from check_text import problems
from experiments.compare_histories import write_csv
from experiments.compare_texts import ANSWERS, load_reports, sentences_of
from facts import Fact, facts_of

FOLDER = Path(__file__).parent / "readers"
SHEETS = (FOLDER / "sheet_1.csv", FOLDER / "sheet_2.csv")
KEY = FOLDER / "key.csv"
GROUPS = ("final", "final-mixed")
MODEL = "qwen3.5_4b"
SENTENCES = 150
YES = {"yes": True, "y": True, "tak": True, "no": False, "n": False, "nie": False}
ANSWER, COMMENT = "correct (yes/no)", "comment"


def as_data(fact: Fact) -> str:
    """The fact without a ready sentence, so that the reader judges the wording alone."""
    parts = [f"type: {fact.type}"] + ([f"stem: {fact.stem}"] if fact.stem else [])
    if fact.type == "cut":
        length, at = fact.numbers
        parts += [f"{'left out' if fact.direction < 0 else 'extra'}: {length}", f"at: {at}"]
    elif fact.type == "part_replaced":
        parts += [f"{name}: {number}" for name, number in zip(("from", "to"), fact.numbers, strict=False)]
    else:
        parts += [f"strongest around: {n}" if n.unit == "Hz" else f"change: {'+' if n.value > 0 else '-'}{n}" for n in fact.numbers]
    return "; ".join([*parts, f"sure: {100 * fact.confidence:.0f} %"])


def sentences_about_changes() -> list[dict[str, str]]:
    rows = []
    for group in GROUPS:
        reports = {(r["song"], r["version"]): facts_of(r["report"]) for r in load_reports(group)}
        for row in json.loads((ANSWERS / f"{group}__{MODEL}.json").read_text(encoding="utf-8")):
            facts = reports[row["song"], row["version"]]
            by_id = {f.id: f for f in facts}
            rows += [{"group": group, "song": row["song"], "version": row["version"], "fact": s.source, "type": by_id[s.source].type,
                      "data": as_data(by_id[s.source]), "sentence": s.text, "our_check": "; ".join(problems(s, facts)) or "passed"}
                     for s in sentences_of(row) if s.source in by_id and s.source.startswith("C")]
    return rows


def spread(rows: list[dict[str, str]], count: int, rng: random.Random) -> list[dict[str, str]]:
    """One sentence per report. The type with the fewest sentences so far is always next, so rare types are used up."""
    rows = rng.sample(rows, len(rows))
    by_type: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        by_type[row["type"]].append(row)
    chosen: list[dict[str, str]] = []
    taken: set[tuple[str, ...]] = set()
    while len(chosen) < count and by_type:
        kind = min(by_type, key=lambda k: (sum(c["type"] == k for c in chosen), len(by_type[k])))
        while by_type[kind] and (report := tuple(by_type[kind][-1][k] for k in ("group", "song", "version"))) in taken:
            by_type[kind].pop()
        if by_type[kind]:
            taken.add(report)
            chosen.append(by_type[kind].pop())
        if not by_type[kind]:
            del by_type[kind]
    return chosen


def make() -> None:
    if any(p.exists() for p in SHEETS):
        raise SystemExit("The sheets exist already and may have answers in them.")
    rng = random.Random(SEED)
    chosen = spread(sentences_about_changes(), SENTENCES, rng)
    rows = [{"id": f"S{i:03}", **row} for i, row in enumerate(chosen, 1)]
    FOLDER.mkdir(exist_ok=True)
    for path in SHEETS:
        order = rng.sample(rows, len(rows))
        with path.open("w", newline="", encoding="utf-8-sig") as f:  # as Excel with Polish settings expects it
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["id", "data", "sentence", ANSWER, COMMENT])
            writer.writerows([r["id"], r["data"], r["sentence"], "", ""] for r in order)
    write_csv(KEY, [{k: v for k, v in r.items() if k not in ("data", "sentence")} for r in rows])
    counts = defaultdict(int)
    for r in rows:
        counts[r["type"]] += 1
    print(len(rows), "sentences,", sum(r["our_check"] == "passed" for r in rows), "passed our check;", dict(counts))


def kappa(a: list[bool], b: list[bool]) -> float | None:
    """Cohen's kappa: agreement beyond chance. None when both always give the same answer, because it is undefined then."""
    x, y = np.asarray(a), np.asarray(b)
    by_chance = x.mean() * y.mean() + (1 - x.mean()) * (1 - y.mean())
    return None if by_chance == 1 else float(((x == y).mean() - by_chance) / (1 - by_chance))


def read_sheet(path: Path) -> dict[str, bool]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        answers = {r["id"]: r[ANSWER].strip().lower() for r in csv.DictReader(f, delimiter=";")}
    if unknown := {a for a in answers.values() if a and a not in YES}:
        raise SystemExit(f"{path.name}: please write yes or no, not {sorted(unknown)}.")
    return {i: YES[a] for i, a in answers.items() if a}


def score() -> None:
    readers = [read_sheet(p) for p in SHEETS]
    with KEY.open(encoding="utf-8", newline="") as f:
        songs = {r["id"]: r["song"] for r in csv.DictReader(f)}
    both = sorted(readers[0].keys() & readers[1].keys())
    if not both:
        raise SystemExit("No sentence has an answer from both readers yet.")
    first, second = ([r[i] for i in both] for r in readers)
    names = [songs[i] for i in both]
    rows = []
    for what, values in {"correct for reader 1": first, "correct for reader 2": second,
                         "correct for both": [a and b for a, b in zip(first, second, strict=True)],
                         "the readers agree": [a == b for a, b in zip(first, second, strict=True)]}.items():
        share, low, high = drawn_again(values, names)
        rows.append({"what": what, "sentences": len(both), "value": share, "low95": low, "high95": high})
    k = kappa(first, second)
    rows.append({"what": "Cohen's kappa", "sentences": len(both), "value": "undefined" if k is None else round(k, 4), "low95": "", "high95": ""})
    write_csv(RESULTS / "readers_summary.csv", rows)
    print(*rows, sep="\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("make", "score"))
    if ap.parse_args().step == "make":
        make()
    else:
        score()


if __name__ == "__main__":
    main()
