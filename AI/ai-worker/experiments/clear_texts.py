"""Are the sentences about cuts and stems clear since the facts and the check were changed?

Usage:  python -m experiments.clear_texts stored | write URL | score

stored  counts the stored sentences that the check rejects now: "cut ... by X s", and cuts without their length or place
write   lets the language model describe the reports of the tuning and check songs again, from the new facts
score   compares these answers with the stored ones, both with the check of today"""

import argparse
import csv
import json
import re

from check_text import Sentence, problems
from experiments.compare_histories import write_csv
from experiments.compare_texts import ANSWERS, load_reports, sentences_of, write
from experiments.paths import RESULTS, WORKER
from facts import Fact, Number, facts_of
from language_model import LlmSettings

MODEL = "qwen3.5:4b"
GROUPS = ("tune", "check", "branches")
NEW = "clear"  # in front of the names of the new answers, so that the stored ones stay
SHEET = WORKER / "article" / "readers" / "sheet_1.csv"
UNCLEAR, INCOMPLETE = "the length of the cut", "the cut is"  # from the messages of check_text.py
ON = r"\b(?:tone|volume|tempo|pitch) on\b"


def sentences_in(name: str, group: str) -> list[tuple[Sentence, Fact, list[str]]]:
    """Every stored sentence with its fact and what the check says about it."""
    reports = {(r["song"], r["version"]): facts_of(r["report"]) for r in load_reports(group)}
    out = []
    for row in json.loads((ANSWERS / f"{name}.json").read_text(encoding="utf-8")):
        facts = reports[row["song"], row["version"]]
        by_id = {f.id: f for f in facts}
        out += [(s, by_id[s.source], problems(s, facts)) for s in sentences_of(row) if s.source in by_id]
    return out


def count(message: str, found: list[tuple[Sentence, Fact, list[str]]]) -> int:
    return sum(any(message in problem for problem in p) for *_, p in found)


def sentences_of_the_sheet() -> list[tuple[Sentence, Fact, list[str]]]:
    """The 150 for the readers, with a fact made from the data in the sheet. Only cuts are checked."""
    with SHEET.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file, delimiter=";"))
    out = []
    for row in rows:
        kind = re.match(r"type: (\w+)", row["data"])[1]
        fact, found = Fact(row["id"], "", kind, ""), []
        if kind == "cut":
            length, at = (Number(float(n), "s") for n in re.findall(r"([\d.]+) s\b", row["data"]))
            fact = Fact(row["id"], "", kind, "", numbers=(length, at), direction=-1 if "left out" in row["data"] else 1)
            found = problems(Sentence(row["sentence"], row["id"]), [fact])
        out.append((Sentence(row["sentence"], row["id"]), fact, found))
    return out


def stored() -> None:
    answers = {"the 150 for the readers": sentences_of_the_sheet()}
    for file in sorted(ANSWERS.glob("*__*.json")):
        if not file.stem.startswith(("stability", NEW)):
            answers[file.stem] = sentences_in(file.stem, file.stem.split("__")[0])
    rows = [{"answers": name, "sentences": len(found), "about_cuts": sum(f.type == "cut" for _, f, _ in found),
             "rejected_now_for_by": count(UNCLEAR, found), "rejected_now_without_length_or_place": count(INCOMPLETE, found),
             "rejected_in_all": sum(bool(p) for *_, p in found)} for name, found in answers.items()]
    write_csv(RESULTS / "text_unclear_cuts.csv", rows)
    print(*rows, sep="\n")
    print(*[s.text for s, _, p in answers["the 150 for the readers"] if p], sep="\n")


def score() -> None:
    rows = []
    for group in GROUPS:
        for when, prefix in (("before", ""), ("after", f"{NEW}-")):
            found = sentences_in(f"{prefix}{group}__{MODEL.replace(':', '_')}", group)
            rows.append({"group": group, "when": when, "sentences": len(found), "passed": sum(not p for *_, p in found),
                         "about_cuts": sum(f.type == "cut" for _, f, _ in found), "cut_by": count(UNCLEAR, found),
                         "cut_without_length_or_place": count(INCOMPLETE, found),
                         "tone_volume_tempo_pitch_on": sum(bool(re.search(ON, s.text)) for s, *_ in found)})
            for s, _, p in found:
                if prefix and p:
                    print(group, "|", s.text, "|", p)
    write_csv(RESULTS / "text_clear.csv", rows)
    print(*rows, sep="\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("stored", "write", "score"))
    ap.add_argument("url", nargs="?", default="http://127.0.0.1:11434")
    a = ap.parse_args()
    if a.step == "stored":
        stored()
    elif a.step == "score":
        score()
    else:
        for group in GROUPS:
            write(group, LlmSettings(a.url, MODEL, 300), f"{NEW}-{group}")


if __name__ == "__main__":
    main()
