"""A small study with people: do the reports help to answer "what was changed, and who did it"?

Usage:  python -m experiments.usefulness make MODEL | score

make   writes the page of the study with sounds and reports, and the right answers next to it (needs the texts of the
       final songs, see compare_texts.py). The page is made of MUSDB18 songs, so it stays outside Git and off the internet.
score  reads the files the participants saved and writes results/usefulness.csv

Everybody gets six histories of four versions, three with the reports of the program and three without. People with an
odd number get the reports for the first, third and fifth history, the others for the rest, so an easy history cannot
favour one side. Which songs and questions are used is drawn, not chosen, and the mistakes of the program stay in."""

import argparse
import json
import random
from pathlib import Path

import numpy as np
import soundfile as sf

from describe import describe
from edits import SOURCE_SR
from experiments.compare_histories import RESAMPLES, write_csv
from experiments.compare_texts import ANSWERS, load_reports
from experiments.histories import SEED
from experiments.paths import HISTORIES, RESULTS
from language_model import Answer

STUDY = HISTORIES.parent / "usefulness"
TEMPLATE = Path(__file__).with_name("usefulness.html")
CASES = 6
STARTS = (3, 5)  # versions 3 to 6 and 5 to 8 take turns
STEPS = 3
WORDINGS = 4  # pairs of texts to choose the nicer one from
AUTHORS = ("Anna", "Borys", "Celina")
OPTIONS = {"stem_gain": "One instrument or the voice was made louder or quieter", "stem_eq": "The tone of one instrument or the voice was changed (equaliser)",
           "stem_reverb": "Reverb was added to one instrument or the voice", "gain": "The whole mix was made louder or quieter",
           "eq": "The tone of the whole mix was changed (equaliser)", "compression": "The whole mix was compressed (loud and quiet moments moved closer)",
           "cut": "A part of the song was cut out", "part_replaced": "A part of the song was replaced with something else",
           "tempo": "The tempo was changed", "pitch": "The pitch was changed"}
Row = dict[str, object]


def text_of(report: Row, answer: str | None) -> str:
    """The text of the program: worded by the language model, or in fixed sentences without an answer of it."""
    return describe(report["report"], (lambda *_: Answer(answer, 0, 0, 0.0)) if answer else None)["text"]


def make_case(number: int, song: str, reports: dict[tuple[str, str], Row], written: dict[tuple[str, str], str],
              rng: random.Random) -> tuple[Row, Row]:
    """What the page shows, and the right answers."""
    first = STARTS[number % len(STARTS)]
    names = [f"v{first + i}" for i in range(STEPS + 1)]
    authors = [rng.choice(AUTHORS), *rng.sample(AUTHORS, STEPS)]
    types = {v: [c["type"] for c in reports[song, v]["true"]] for v in names[1:]}
    who, what = rng.sample(names[1:], 2)
    while len(types[who]) > 1:  # "who did it" asks about one change
        who, what = rng.sample(names[1:], 2)
    shown = {"versions": [{"name": f"Version {i + 1}", "author": author, "sound": f"sounds/case{number + 1}-{i + 1}.flac",
                           "report": text_of(reports[song, v], written.get((song, v))) if i else None}
                          for i, (v, author) in enumerate(zip(names, authors, strict=True))],
             "who": OPTIONS[types[who][0]], "what": names.index(what) + 1}
    return shown, {"song": song, "versions": names, "who": authors[names.index(who)], "what": sorted(types[what])}


def make(model: str) -> None:
    reports = {(r["song"], r["version"]): r for r in load_reports("final")}
    answers = json.loads((ANSWERS / f"final__{model.replace(':', '_')}.json").read_text(encoding="utf-8"))
    written = {(a["song"], a["version"]): a["text"] for a in answers if "text" in a}
    rng = random.Random(SEED)
    songs = rng.sample(sorted({song for song, _ in reports}), CASES)
    cases, key = zip(*(make_case(i, song, reports, written, rng) for i, song in enumerate(songs)), strict=True)
    others = [(text_of(r, written[k]), text_of(r, None)) for k, r in reports.items() if k in written and k[0] not in songs]
    pairs = rng.sample([p for p in others if p[0] != p[1]], WORDINGS)
    wordings = [dict(zip(rng.sample(("language model", "fixed"), 2), "AB", strict=True)) for _ in pairs]
    texts = [{letter: pair[0] if by == "language model" else pair[1] for by, letter in order.items()}
             for pair, order in zip(pairs, wordings, strict=True)]
    sounds = STUDY / "page" / "sounds"
    sounds.mkdir(parents=True, exist_ok=True)
    for i, (song, right) in enumerate(zip(songs, key, strict=True)):
        for n, version in enumerate(right["versions"]):
            y = sf.read(HISTORIES / "final" / song / f"{version}.flac", dtype="float32")[0]
            sf.write(sounds / f"case{i + 1}-{n + 1}.flac", y, SOURCE_SR, subtype="PCM_16")
    data = json.dumps({"cases": cases, "options": OPTIONS, "authors": AUTHORS, "wordings": texts}).replace("<", "\\u003c")
    (STUDY / "page" / "index.html").write_text(TEMPLATE.read_text(encoding="utf-8").replace("/*DATA*/null", data), encoding="utf-8")
    (STUDY / "key.json").write_text(json.dumps({"cases": key, "wordings": wordings}, indent=1), encoding="utf-8")
    (STUDY / "answers").mkdir(exist_ok=True)
    print(f"Open {STUDY / 'page' / 'index.html'} and collect the saved files in {STUDY / 'answers'}")


def judged(person: Row, key: Row) -> list[Row]:
    """One row per history: was the answer right, and how long did it take."""
    rows = []
    for given, right in zip(person["cases"], key["cases"], strict=True):
        said, true = set(given["what"]), set(right["what"])
        rows.append({"person": person["person"], "report": given["report"], "who_right": given["who"] == right["who"],
                     "what_right": said == true, "correct": len(said & true) / len(said) if said else 0.0,
                     "complete": len(said & true) / len(true), "sure": given["sure"], "seconds": given["seconds"]})
    return rows


def summary(rows: list[Row]) -> list[Row]:
    """With and without the reports, and the difference with a 95 % range from drawing the people again and again."""
    people = sorted({r["person"] for r in rows})
    table = []
    for measure in ("who_right", "what_right", "correct", "complete", "sure", "seconds"):
        each = np.array([[np.mean([r[measure] for r in rows if r["person"] == p and r["report"] == side]) for side in (True, False)]
                         for p in people])
        rng = np.random.default_rng(SEED)
        draws = [np.diff(each[rng.integers(0, len(people), len(people))].mean(axis=0))[0] * -1 for _ in range(RESAMPLES)]
        low, high = np.percentile(draws, [2.5, 97.5])
        with_report, without = each.mean(axis=0)
        table.append({"measure": measure, "people": len(people), "with_report": round(float(with_report), 3),
                      "without": round(float(without), 3), "difference": round(float(with_report - without), 3),
                      "low": round(float(low), 3), "high": round(float(high), 3)})
    return table


def score() -> None:
    key = json.loads((STUDY / "key.json").read_text(encoding="utf-8"))
    people = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((STUDY / "answers").glob("*.json"))]
    if not people:
        raise SystemExit(f"No answers in {STUDY / 'answers'} yet.")
    table = summary([row for person in people for row in judged(person, key)])
    write_csv(RESULTS / "usefulness.csv", table)
    print(*table, sep="\n")
    for question in people[0]["ratings"]:
        print(question, sorted(p["ratings"][question] for p in people))
    chosen = [next((by for by, letter in order.items() if letter == given), "no difference")
              for p in people for given, order in zip(p["wordings"], key["wordings"], strict=True)]
    print({name: chosen.count(name) for name in ("language model", "fixed", "no difference")})
    print(*(f"{p['person']}: {p['comment']}" for p in people if p["comment"]), sep="\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("make", "score"))
    ap.add_argument("model", nargs="?", default="qwen3.5:4b")
    a = ap.parse_args()
    if a.step == "make":
        make(a.model)
    else:
        score()


if __name__ == "__main__":
    main()
