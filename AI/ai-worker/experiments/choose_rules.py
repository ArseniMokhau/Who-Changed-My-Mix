"""Do the rules that name the changes also work when several things were changed, and can they learn it?

Usage:  python -m experiments.choose_rules choose|fit

choose  answers for the tuning songs, always with rules fitted without the song, and for the check songs with rules
        fitted on all tuning songs
fit     saves the second set and the rule that picks it as results/several_rules.json, before the final songs are opened

Five ways to fit the same kind of rule:
as it is                  learned from single steps only (section 15 of EXPERIMENTS.md)
edits from their measure  the same, but cuts, replaced parts, tempo and pitch only look at their own measure
all pairs                 learned from single steps and from pairs with several changes
both                      both of these
two sets                  one more yes or no rule, "one step or several?", picks between the rules of "as it is" and of "all pairs"."""

import argparse
import json
from collections.abc import Callable

import numpy as np

from changed import difference_clues
from classify import SCOPES, SURE, Clues, probability
from experiments.compare_approaches import Judge, Names, exactness, kind_of, named_by, share
from experiments.compare_histories import FOLDS, Pair, comparable, examples, fit_rule, load_pairs, write_csv
from experiments.paths import RESULTS

SEVERAL_RULES = RESULTS / "several_rules.json"
OWN_MEASURE = {"cut": "cut", "part_replaced": "replaced", "tempo": "tempo", "pitch": "pitch"}
WAYS = {"as it is": (False, False), "edits from their measure": (True, False), "all pairs": (False, True), "both": (True, True)}
TWO_SETS = "two sets"
GROUPS = {"single steps": "", "steps": "-steps", "mixtures": "-mixed", "harmless copies": "-extra"}
Rules = dict[str, dict]
RulesFor = Callable[[Pair], Rules]  # which rules answer for a pair


def fit_way(way: str, single: list[Pair], several: list[Pair]) -> RulesFor:
    if way == TWO_SETS:
        return two_sets(fit_one("as it is", single, several), fit_one("all pairs", single, several), fit_gate(single, several))
    rules = fit_one(way, single, several)
    return lambda _pair: rules


def fit_gate(single: list[Pair], several: list[Pair]) -> dict:
    """Is there one step between the versions, or several?"""
    pairs = single + [p for p in several if comparable(p)]
    return fit_rule([difference_clues(p["with_stems"], p["stems"]) for p in pairs], np.arange(len(pairs)) >= len(single))


def two_sets(one: Rules, several: Rules, gate: dict) -> RulesFor:
    return lambda p: several if probability(gate, difference_clues(p["with_stems"], p["stems"])) > SURE else one


def fit_one(way: str, single: list[Pair], several: list[Pair]) -> Rules:
    own_measure, learn_several = WAYS[way]
    pairs = [p for p in single + several if comparable(p)] if learn_several else single
    rules = {}
    for kind in SCOPES:
        clues, right, _ = examples(pairs, "with_stems", kind)
        if own_measure and kind in OWN_MEASURE:
            clues = [_only(c, OWN_MEASURE[kind]) for c in clues]
        rules[kind] = fit_rule(clues, right)
    return rules


def _only(clues: Clues, name: str) -> Clues:
    return {n: clues[n] for n in (name, f"log_{name}")}


def judge_with(rules_for: RulesFor) -> Judge:
    def judge(pair: Pair) -> Names:
        rules = rules_for(pair)
        return named_by(lambda kind, clues: probability(rules[kind], clues) > SURE)(pair) if comparable(pair) else set()
    return judge


def group_rows(way: str, songs: str, found: list[tuple[Pair, Names]]) -> list[dict[str, object]]:
    rows = []
    for group, ending in GROUPS.items():
        here = [(p, f) for p, f in found if str(p["split"]).removeprefix(songs) == ending and kind_of(p) != "unknown"]
        if group == "harmless copies":
            value, low, high = share([bool(f) for _, f in here], [str(p["song"]) for p, _ in here])
            rows.append({"songs": songs, "way": way, "group": group, "pairs": len(here), "false_alarms": value, "low": low, "high": high})
        else:
            rows.append({"songs": songs, "way": way, "group": group, "pairs": len(here), "false_alarms": "",
                         **exactness([f for _, f in here], [p for p, _ in here])})
    return rows


def cross_validated(way: str, single: list[Pair], several: list[Pair], extra: list[Pair]) -> list[tuple[Pair, Names]]:
    names = sorted({str(p["song"]) for p in single})
    out = []
    for fold in range(FOLDS):
        left_out = set(names[fold::FOLDS])
        judge = judge_with(fit_way(way, *([p for p in pairs if p["song"] not in left_out] for pairs in (single, several))))
        out += [(p, judge(p)) for p in single + several + extra if p["song"] in left_out]
    return out


def several_of(songs: str) -> list[Pair]:
    return load_pairs(f"{songs}-steps") + load_pairs(f"{songs}-mixed")


def by_type(way: str, songs: str, found: list[tuple[Pair, Names]]) -> list[dict[str, object]]:
    rows = []
    for kind in SCOPES:
        true = [{c["type"] for c in p["true"]} for p, _ in found]
        said = [{n.split(":")[0] for n in f} for _, f in found]
        has = np.array([kind in t for t in true])
        says = np.array([kind in s for s in said])
        rows.append({"songs": songs, "way": way, "type": kind, "pairs": int(has.sum()), "found": int((has & says).sum()),
                     "wrongly_said": int((~has & says).sum())})
    return rows


def choose() -> None:
    single, several, extra = load_pairs("tune"), several_of("tune"), load_pairs("tune-extra")
    asked = load_pairs("check") + several_of("check") + load_pairs("check-extra")
    rows, types = [], []
    for way in (*WAYS, TWO_SETS):
        tuning = cross_validated(way, single, several, extra)
        judge = judge_with(fit_way(way, single, several))
        checking = [(p, judge(p)) for p in asked]
        for songs, found in (("tune", tuning), ("check", checking)):
            rows += group_rows(way, songs, found)
            types += by_type(way, songs, [(p, f) for p, f in found if str(p["split"]).endswith(("-steps", "-mixed"))])
    columns = list(dict.fromkeys(name for row in rows for name in row))
    write_csv(RESULTS / "several_ways.csv", [{c: row.get(c, "") for c in columns} for row in rows])
    write_csv(RESULTS / "several_types.csv", types)
    for r in rows:
        print(r["songs"], f"{r['way']:25} {r['group']:16}", r["pairs"], r.get("exactly_right", ""), r["low"], r["high"],
              r.get("correct", ""), r.get("complete", ""), r["false_alarms"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("choose", "fit"))
    if ap.parse_args().step == "choose":
        choose()
    else:
        single, several = load_pairs("tune"), several_of("tune")
        rules = {"several_steps": fit_gate(single, several), "with_stems": fit_one("all pairs", single, several)}
        SEVERAL_RULES.write_text(json.dumps(rules, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
