"""The last test of the comparison of two versions, on songs that nothing was chosen or fitted on.

Usage:  python -m experiments.final_histories test|program

test     every method answers once. It refuses to run again, so nobody can tune on these songs afterwards.
program  asks the program of today and shows where it differs from the answers of the test. Nothing is chosen here.

names    what was changed: the program, the rules of choose_rules.py, and the two best other methods of section 17
notices  whether anything was changed at all: a name, or the yes or no model of changed.py. "Too little in common" counts
         as noticed."""

import argparse
import csv
import json

import numpy as np

from changed import RULE as CHANGED_RULE
from classify import RULES, SEVERAL_RULES, SURE, difference_clues, named_changes, probability
from experiments.choose_rules import GROUPS, RulesFor, by_type, group_rows, judge_with, several_of, two_sets
from experiments.compare_approaches import Names, fit_forest, fit_rules, kind_of, share, true_names
from experiments.compare_histories import Pair, amounts, answer, comparable, confidence, load_pairs, write_csv
from experiments.extra_pairs import WEAK
from experiments.paths import RESULTS

PROGRAM = "the program"
NEW_RULES = "with a second set of rules"
FIRST = RESULTS / "final_histories_names.csv"


def noticed_group(pair: Pair) -> str:
    kind, split = kind_of(pair), str(pair["split"])
    if kind == "unknown":
        return "unknown, weak" if str(pair["version"]).removeprefix("unknown-") in WEAK else "unknown"
    if kind == "harmless":
        return "harmless copies"
    return "several steps" if split.endswith("-steps") else "mixtures" if split.endswith("-mixed") else "single steps"


def notices(pairs: list[Pair], named: list[Names]) -> list[dict[str, object]]:
    """Per group, and per kind of file for the unknown changes and the harmless copies."""
    rule = json.loads(CHANGED_RULE.read_text(encoding="utf-8"))
    changed = [probability(rule, difference_clues(p["with_stems"], p["stems"])) > SURE or not comparable(p) for p in pairs]
    has_name = [bool(n) for n in named]
    methods = {"a name": has_name, "yes or no model": changed, PROGRAM: [a or b for a, b in zip(has_name, changed, strict=True)]}
    groups: dict[str, list[int]] = {}
    for i, p in enumerate(pairs):
        groups.setdefault(noticed_group(p), []).append(i)
        if kind_of(p) != "changed":
            groups.setdefault(str(p["version"]), []).append(i)
    rows = []
    for group, here in groups.items():
        for method, flagged in methods.items():
            value, low, high = share([flagged[i] for i in here], [str(pairs[i]["song"]) for i in here])
            rows.append({"group": group, "method": method, "pairs": len(here), "flagged": value, "low": low, "high": high})
    return rows


def test() -> None:
    if FIRST.exists():
        raise SystemExit(f"{FIRST.name} exists: the final songs have been used.")
    pairs = load_pairs("final") + several_of("final") + load_pairs("final-extra")
    learn = load_pairs("tune")
    one = json.loads(RULES.read_text(encoding="utf-8"))["with_stems"]
    second = json.loads(SEVERAL_RULES.read_text(encoding="utf-8"))
    rules: dict[str, RulesFor] = {PROGRAM: lambda _pair: one, NEW_RULES: two_sets(one, second["with_stems"], second["several_steps"])}
    named: dict[str, list[Names]] = {name: [judge_with(r)(p) for p in pairs] for name, r in rules.items()}
    by_hand = fit_rules(learn)
    named |= {"hand-written rules": [by_hand(p) if comparable(p) else set() for p in pairs],
              "random forest": [n if comparable(p) else set() for n, p in zip(fit_forest(learn)(pairs), pairs, strict=True)]}

    names, types = [], []
    for method, found in named.items():
        both = list(zip(pairs, found, strict=True))
        names += group_rows(method, "final", both)
        for group, ending in GROUPS.items():
            if group != "harmless copies":
                here = [(p, f) for p, f in both if p["split"] == f"final{ending}"]
                types += [{"group": group, **row} for row in by_type(method, "final", here)]
    columns = list(dict.fromkeys(name for row in names for name in row))
    write_csv(FIRST, [{c: row.get(c, "") for c in columns} for row in names])
    write_csv(RESULTS / "final_histories_types.csv", types)
    write_csv(RESULTS / "final_histories_noticed.csv",
              [{"rules": r, **row} for r in rules for row in notices(pairs, named[r])])
    write_csv(RESULTS / "final_histories_pairs.csv",
              [{"split": p["split"], "song": p["song"], "version": p["version"], "true": "; ".join(sorted(true_names(p))),
                **{m: "; ".join(sorted(found[i])) for m, found in named.items()}} for i, p in enumerate(pairs)])
    errors, sure = [], []
    for name, r in rules.items():
        for group, ending in GROUPS.items():
            if group == "harmless copies":
                continue
            answered = [(p, {"with_stems": answer(p, {"with_stems": r(p)}, "with_stems")}) for p in pairs
                        if p["split"] == f"final{ending}" and comparable(p)]
            errors += [{"rules": name, "group": group, **row} for row in amounts(answered, "final")]
            sure += [{"rules": name, "group": group, **row} for row in confidence(answered, "final")]
    write_csv(RESULTS / "final_histories_amounts.csv", errors)
    write_csv(RESULTS / "final_histories_confidence.csv", sure)
    for row in names:
        print(row)
    print("songs:", len(np.unique([p["song"] for p in pairs])))


def program() -> None:
    pairs = load_pairs("final") + several_of("final") + load_pairs("final-extra")
    found = [{f"{kind}:{stem}" if stem else kind for kind, stem, _ in named_changes(p["with_stems"], p["stems"])} if comparable(p)
             else set() for p in pairs]
    rows = group_rows("the program now", "final", list(zip(pairs, found, strict=True)))
    columns = list(dict.fromkeys(name for row in rows for name in row))
    write_csv(RESULTS / "final_histories_program.csv", [{c: row.get(c, "") for c in columns} for row in rows])
    print(*rows, sep="\n")
    with (RESULTS / "final_histories_pairs.csv").open(encoding="utf-8", newline="") as file:
        tested = [set(filter(None, row[NEW_RULES].split("; "))) for row in csv.DictReader(file)]
    for p, now, then in zip(pairs, found, tested, strict=True):
        if now != then:
            print(p["split"], p["song"], p["version"], "no longer said:", sorted(then - now), "new:", sorted(now - then))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("test", "program"))
    if ap.parse_args().step == "test":
        test()
    else:
        program()


if __name__ == "__main__":
    main()
