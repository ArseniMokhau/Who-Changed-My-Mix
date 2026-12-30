"""Tests the texts of describe.py on the version histories: what a language model gets right, and what the check catches.

Usage:  python -m experiments.compare_texts reports [GROUP ...] | write GROUP MODEL URL | stability MODEL URL [GROUP]
        | speed MODEL URL | mistakes | score

reports    makes the JSON reports: every step of the chains (v1 to v8), the branches, and the pairs of extra_pairs.py
write      lets a model describe every report once and keeps its raw answers; GROUP is tune, check or branches
stability  describes 40 of the branches five times each, at two temperatures
speed      times 20 of the branches, one after another
mistakes   puts known mistakes into correct sentences and counts how many the check finds
score      writes the tables"""

import argparse
import json
import random
import re
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import replace
from functools import partial
from itertools import combinations
from pathlib import Path

import numpy as np
import soundfile as sf

from check_text import Sentence, problems
from describe import messages_for, read_sentences, schema_for
from experiments.compare_histories import LEVELS, RESAMPLES, STEMS, write_csv
from experiments.extra_pairs import HARMLESS, UNKNOWN
from experiments.paths import HISTORIES, RESULTS
from experiments.several_changes import SIZES
from facts import Fact, facts_of
from language_model import LlmSettings, UnusableAnswerError, ask
from report import report_from

REPORTS, ANSWERS = HISTORIES / "reports", HISTORIES / "answers"
CHAIN = ("v2", "v3", "v4", "v5", "v6", "v7", "v8")
BRANCHES = tuple(f"v3-{b}" for b in ("compression", "cut", "eq", "gain", "pitch", "replaced", "reverb", "speed", "stem-eq",
                                      "stem-gain", "stem-removed", "stem-reverb", "tempo"))
# the prompt was written on `tune`; `check` then showed gaps in the check, so `branches` is the clean test
UNCHANGED = ("v3-mp3", "v3-same")
EXTRA = tuple(f"harmless-{n}" for n in HARMLESS["check"]) + tuple(f"unknown-{n}" for n in UNKNOWN)
# the last two of the check songs are only needed by compare_approaches.py; the final songs are for the last test
MIXTURES = tuple(f"mixed-{i}" for i in range(len(SIZES)))
GROUPS = {"tune": ("tune", CHAIN), "check": ("check", CHAIN), "branches": ("check", BRANCHES),
          "tune-rest": ("tune", BRANCHES + UNCHANGED), "check-rest": ("check", UNCHANGED), "extra": ("check-extra", EXTRA),
          "final": ("final", CHAIN + BRANCHES), "final-mixed": ("final-mixed", MIXTURES)}
RUNS, STABLE_REPORTS, TEMPERATURES = 5, 40, (0.0, 0.8)
TIMED_REPORTS = 20
AT_ONCE = 2  # questions; the server needs OLLAMA_NUM_PARALLEL=2
SEED = 0


def report_song(group: str, song: str) -> None:
    out = REPORTS / f"{group}__{song}.json"
    if out.exists():
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    split, wanted = GROUPS[group]
    folder = HISTORIES / split / song
    versions = {v["id"]: v for v in json.loads((folder / "history.json").read_text(encoding="utf-8"))["versions"]}
    needed = sorted({*wanted, *(versions[v]["parent"] for v in wanted)})
    with np.load(LEVELS / f"{split}__{song}.npz") as file:
        stored = {v: dict(zip(("mix", *STEMS), file[v].astype(np.float64), strict=True)) for v in needed}
    audio = {v: sf.read(folder / f"{v}.flac", dtype="float32")[0] for v in needed}
    rows = []
    for v in wanted:
        parent = versions[v]["parent"]
        rows.append({"split": group, "song": song, "version": v, "true": versions[v]["changes"],
                     "report": report_from(audio[parent], audio[v], stored[parent], stored[v])})
    out.write_text(json.dumps(rows), encoding="utf-8")


def load_reports(split: str) -> list[dict]:
    return [r for f in sorted(REPORTS.glob(f"{split}__*.json")) for r in json.loads(f.read_text(encoding="utf-8"))]


def answer(settings: LlmSettings, facts: list[Fact], temperature: float = 0.0, seed: int = 0) -> dict:
    """A bad answer counts as a result, a missing server does not."""
    try:
        a = ask(settings, messages_for(facts), schema_for(facts), temperature, seed)
        return {"text": a.text, "tokens_in": a.tokens_in, "tokens_out": a.tokens_out, "seconds": a.seconds}
    except UnusableAnswerError as error:
        return {"error": str(error)}


def save(name: str, rows: list[dict]) -> None:
    ANSWERS.mkdir(parents=True, exist_ok=True)
    (ANSWERS / f"{name.replace(':', '_')}.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")


def write(split: str, settings: LlmSettings, name: str = "") -> None:
    with_facts = [(r, facts) for r in load_reports(split) if (facts := facts_of(r["report"]))]
    with ThreadPoolExecutor(AT_ONCE) as pool:
        answers = list(pool.map(partial(answer, settings), [facts for _, facts in with_facts]))
    rows = [{k: r[k] for k in ("split", "song", "version")} | a for (r, _), a in zip(with_facts, answers, strict=True)]
    save(f"{name or split}__{settings.model}", rows)


def sentences_of(row: dict) -> list[Sentence]:
    try:
        return read_sentences(row["text"]) if "text" in row else []
    except UnusableAnswerError:
        return []


def stated(sentences: list[Sentence], facts: list[Fact]) -> frozenset[str]:
    """What a text says: the facts with a sentence that passed the check."""
    return frozenset(s.source for s in sentences if not problems(s, facts))


def stability(settings: LlmSettings, group: str = "branches") -> None:
    with_facts = [(r, facts) for r in load_reports(group) if (facts := facts_of(r["report"]))]
    chosen = random.Random(SEED).sample(with_facts, STABLE_REPORTS)
    rows = []
    for temperature in TEMPERATURES:
        for r, facts in chosen:
            with ThreadPoolExecutor(AT_ONCE) as pool:
                runs = list(pool.map(partial(answer, settings, facts, temperature), range(RUNS)))
            rows.append({k: r[k] for k in ("song", "version")} | {"temperature": temperature, "runs": runs})
    save(f"stability-{group}__{settings.model}", rows)


def stability_table() -> list[dict]:
    """How often five descriptions of one report are the same text, and how often two of them say the same facts."""
    table = []
    for file in sorted(ANSWERS.glob("stability-*.json")):
        group = file.stem.split("__")[0].removeprefix("stability-")
        facts_by = {(r["song"], r["version"]): facts_of(r["report"]) for r in load_reports(group)}
        rows = json.loads(file.read_text(encoding="utf-8"))
        for temperature in TEMPERATURES:
            texts, agree, right = [], [], []
            for row in (r for r in rows if r["temperature"] == temperature):
                facts = facts_by[row["song"], row["version"]]
                said = [stated(sentences_of(a), facts) for a in row["runs"]]
                texts.append(len({a.get("text") for a in row["runs"]}))
                agree += [a == b for a, b in combinations(said, 2)]
                right += [f.id in s for s in said for f in facts]
            table.append({"group": group, "model": file.stem.split("__")[1], "temperature": temperature, "reports": len(texts), "runs": RUNS,
                          "always_the_same_text": round(float(np.mean(np.array(texts) == 1)), 4),
                          "two_runs_say_the_same_facts": round(float(np.mean(agree)), 4),
                          "facts_said_correctly": round(float(np.mean(right)), 4)})
    return table


def speed(settings: LlmSettings) -> None:
    facts = [f for r in load_reports("branches") if (f := facts_of(r["report"]))]
    answer(settings, facts[0])  # loads the model
    timed = [answer(settings, f) for f in random.Random(SEED).sample(facts, TIMED_REPORTS)]
    row = {"model": settings.model, "reports": len(timed)}
    row |= {f"median_{k}": round(float(np.median([a[k] for a in timed])), 2) for k in ("seconds", "tokens_in", "tokens_out")}
    row["slowest_seconds"] = round(max(a["seconds"] for a in timed), 2)
    write_csv(RESULTS / f"text_speed_{settings.model.replace(':', '_')}.csv", [row])
    print(row)


def _swap(text: str, pairs: dict[str, str]) -> str:
    return re.sub(r"(?<![’'])\b(" + "|".join(pairs) + r")\b", lambda m: pairs[m[1]], text, count=1)


OPPOSITE = {"louder": "quieter", "quieter": "louder", "faster": "slower", "slower": "faster", "higher": "lower", "lower": "higher",
            "increased": "reduced", "reduced": "increased", "boosted": "reduced", "raised": "lowered", "lowered": "raised"}
OTHER_STEM = {"drums": "vocals", "vocals": "bass", "bass": "drums"}
OTHER_TYPE = {"reverb": "distortion", "compressed": "equalised", "tempo": "pitch", "pitch": "tempo", "removed": "added",
              "replaced": "cut", "added": "removed"}


INVENTED = {"pitch": " and the pitch was raised.", "everb": " and the drums got more reverb.", "guitar": " and a guitar was added.",
            "compress": " with some compression."}  # only what the sentence does not say already


def mistakes_in(s: Sentence, facts: list[Fact], rng: random.Random) -> dict[str, Sentence]:
    """The same sentence with one mistake each. Mistakes that change nothing are left out."""
    texts = {
        "number a little wrong": re.sub(r"\d+\.\d", lambda m: f"{float(m[0]) + rng.choice((0.2, 0.5, 1)):.1f}", s.text, count=1),
        "number ten times too large": re.sub(r"(\d+)\.(\d)", r"\1\2", s.text, count=1),
        "wrong unit": _swap(s.text, {"dB": "Hz", "s": "dB", "semitones": "dB"}),
        "wrong direction": _swap(s.text, OPPOSITE),
        "wrong stem": _swap(s.text, OTHER_STEM),
        "wrong type of change": _swap(s.text, OTHER_TYPE),
        "invented change added": s.text.rstrip(".") + rng.choice([more for word, more in INVENTED.items() if word not in s.text]),
        "opinion added": s.text.rstrip(".") + rng.choice((" to make it clearer.", ", which sounds better.",
                                                         ", probably because the mix was too thin.", ", giving it more depth.")),
        "doubt added": re.sub(r"\b(was|were|went)\b", r"\1 probably", s.text, count=1),
        "added to the stem, not the stem": re.sub(r"(?i)^(the )?(vocals|drums|bass|other instruments) (was|were) added.*",
                                                  r"Something was added to the \2.", s.text),
    }
    out = {name: replace(s, text=text) for name, text in texts.items() if text != s.text}
    others = [f for f in facts if f.id != s.source]
    return out | ({"belongs to another fact": replace(s, source=rng.choice(others).id)} if others else {})


def mistakes() -> None:
    rng, rows = random.Random(SEED), []
    for file in sorted(ANSWERS.glob("branches__*.json")):
        reports = {(r["song"], r["version"]): facts_of(r["report"]) for r in load_reports("branches")}
        for row in json.loads(file.read_text(encoding="utf-8")):
            facts = reports[row["song"], row["version"]]
            for s in sentences_of(row):
                if not problems(s, facts):
                    rows += [(name, bool(problems(wrong, facts)), wrong.text) for name, wrong in mistakes_in(s, facts, rng).items()]
    found = defaultdict(list)
    for name, caught, _ in rows:
        found[name].append(caught)
    table = [{"mistake": n, "sentences": len(v), "found": sum(v), "share": round(sum(v) / len(v), 4)} for n, v in found.items()]
    write_csv(RESULTS / "text_mistakes.csv", table)
    for t in table:
        print(t)
    for name, caught, text in rows:
        if not caught:
            print("MISSED", name, "|", text)


def summary(file: Path) -> tuple[list[dict], dict]:
    split, model = file.stem.split("__")
    reports = {(r["song"], r["version"]): r for r in load_reports(split)}
    rows, per_song = [], defaultdict(list)
    broken = 0
    for row in json.loads(file.read_text(encoding="utf-8")):
        facts = facts_of(reports[row["song"], row["version"]]["report"])
        sentences = sentences_of(row)
        broken += not sentences
        wrong = [problems(s, facts) for s in sentences]
        per_song[row["song"]].append((len(stated(sentences, facts)), len(facts)))
        rows += [{"split": split, "model": model, "song": row["song"], "version": row["version"], "source": s.source,
                  "text": s.text, "problems": "; ".join(w)} for s, w in zip(sentences, wrong, strict=True)]
    flat = [x for v in per_song.values() for x in v]
    rng, names = np.random.default_rng(SEED), list(per_song)
    draws = [np.mean([x[0] == x[1] for i in rng.integers(0, len(names), len(names)) for x in per_song[names[i]]]) for _ in range(RESAMPLES)]
    low, high = np.percentile(draws, [2.5, 97.5])
    return rows, {"split": split, "model": model, "reports": len(flat), "no_usable_answer": broken, "sentences": len(rows),
                  "facts": sum(x[1] for x in flat),
                  "facts_said_correctly": round(sum(x[0] for x in flat) / sum(x[1] for x in flat), 4),
                  "texts_without_any_problem": round(float(np.mean([x[0] == x[1] for x in flat])), 4), "low": round(float(low), 4),
                  "high": round(float(high), 4)}


def score() -> None:
    rows, table = [], []
    for file in sorted(f for split in GROUPS for f in ANSWERS.glob(f"{split}__*.json")):
        sentences, line = summary(file)
        rows += sentences
        table.append(line)
        print(json.dumps(line))
        kinds = Counter(re.sub(r"'[^']*'|\([^)]*\)|number \S+( \S+)? is", "…", p) for r in sentences if r["problems"]
                        for p in r["problems"].split("; "))
        print(kinds.most_common(12))
    write_csv(RESULTS / "text_sentences.csv", rows)
    write_csv(RESULTS / "text_summary.csv", table)
    stable = stability_table()
    write_csv(RESULTS / "text_stability.csv", stable)
    print(*stable, sep="\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("reports", "write", "stability", "speed", "mistakes", "score"))
    ap.add_argument("rest", nargs="*")
    a = ap.parse_args()
    if a.step == "reports":
        songs = [f.stem.split("__", 1) for f in sorted(LEVELS.glob("*.npz"))]
        jobs = [(group, song) for group in a.rest or GROUPS for s, song in songs if s == GROUPS[group][0]]
        with ProcessPoolExecutor(4) as pool:
            list(pool.map(report_song, *zip(*jobs, strict=True)))
    elif a.step == "write":
        split, model, url = a.rest
        write(split, LlmSettings(url, model, 300))
    elif a.step == "stability":
        model, url, *group = a.rest
        stability(LlmSettings(url, model, 300), *group)
    elif a.step == "speed":
        model, url = a.rest
        speed(LlmSettings(url, model, 300))
    elif a.step == "mistakes":
        mistakes()
    else:
        score()


if __name__ == "__main__":
    main()
