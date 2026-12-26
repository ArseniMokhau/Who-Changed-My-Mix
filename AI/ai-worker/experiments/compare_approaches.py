"""Compares all approaches on the same pairs: rules, learned classifiers, anomaly detection, language models, the detector.

Usage:  python -m experiments.compare_approaches choose | detector | llm tune-sample|all MODEL URL PROMPT | speed | score | rule

choose    compares the kinds of anomaly detection, and rules with learned classifiers, on the tuning songs only
detector  asks the detector (v3) about every new version without showing it the old one
llm       lets a language model name the changes from the metrics alone (llm_alone.py)
speed     times the steps for 20 pairs
rule      fits changed_rule.json, the yes or no model of the program, on the tuning songs
score     learns on the tuning songs, answers for the check songs once and writes the tables

Two questions are asked. "Was it changed?": 400 changed pairs, 100 with an unknown kind of change, and 160 harmless
copies. "What was done?": the 440 pairs of section 15 of EXPERIMENTS.md, answered exactly right or not."""

import argparse
import json
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import measures
from analysis_result import detected_edits, file_probabilities
from changed import RULE as CHANGED_RULE
from classify import RULES, SCOPES, SONG_TYPES, STEM_TYPES, SURE, Clues, difference_clues, probability
from compare import SR as COMPARE_SR
from compare import compare_aligned
from detector import THRESHOLD, Detector
from experiments.compare_histories import FOLDS, RESAMPLES, STEMS, Pair, examples, fit_rule, load_pairs, write_csv
from experiments.compare_texts import ANSWERS as TEXTS
from experiments.compare_texts import AT_ONCE, load_reports, sentences_of, stated
from experiments.extra_pairs import FULL_MIX
from experiments.llm_alone import name_changes
from experiments.paths import HISTORIES, RESULTS, WEIGHTS
from experiments.ranking import ranked_above
from experiments.rule_list import fit_limits, holds
from experiments.unusual import METHODS, Unusual, fit_unusual
from facts import Fact, facts_of
from language_model import LlmSettings
from model import SR
from report import analyse, tables

UNUSUAL = "one-class SVM"  # noticed most on the tuning songs, see `choose`; four of the five were nearly equal
ANSWERS = HISTORIES / "approaches"
DETECTOR = ANSWERS / "detector.json"
TREES = 300
TIMED_PAIRS = 20
ALONE = "language model alone"
# how far an amount may be off and still count as right
CLOSE = {"tempo": 1.0, "pitch": 0.25, "cut": 0.5, "part_replaced": 0.5, "gain": 1.0, "stem_gain": 1.0, "eq": 2.0, "stem_eq": 2.0}
SOLVED = ("v3", "v3-eq", "v3-compression", "v3-reverb", "v3-stem-reverb", "v3-stem-gain", "v3-mp3")  # examples for the prompt
Names = set[str]
Judge = Callable[[Pair], Names]


def true_names(pair: Pair) -> Names:
    return {c["type"] + (f":{c['stem']}" if c["stem"] else "") for c in pair["true"]}


def kind_of(pair: Pair) -> str:
    """changed, unknown or harmless."""
    if str(pair["version"]).startswith("unknown"):
        return "unknown"
    return "changed" if pair["true"] else "harmless"


def named_by(answers: Callable[[str, Clues], bool]) -> Judge:
    """One yes/no question per type, and per stem for the types that concern one."""
    def judge(pair: Pair) -> Names:
        whole = {k for k in SONG_TYPES if answers(k, pair["with_stems"])}
        return whole | {f"{k}:{s}" for k in STEM_TYPES for s in STEMS if answers(k, pair["stems"][s])}
    return judge


def fit_rules(pairs: list[Pair]) -> Judge:
    limits = {k: fit_limits(k, *examples(pairs, "with_stems", k)[:2]) for k in SCOPES}
    return named_by(lambda kind, clues: holds(clues, limits[kind]))


def fit_regression(pairs: list[Pair]) -> Judge:
    rules = {k: fit_rule(*examples(pairs, "with_stems", k)[:2]) for k in SCOPES}
    return named_by(lambda kind, clues: probability(rules[kind], clues) > SURE)


def fit_forest(pairs: list[Pair]) -> Callable[[list[Pair]], list[Names]]:
    """One random forest per type. It answers for many pairs at once, because a single answer is slow."""
    models = {}
    for kind in SCOPES:
        clues, right, _ = examples(pairs, "with_stems", kind)
        models[kind] = RandomForestClassifier(TREES, min_samples_leaf=2, class_weight="balanced", random_state=0, n_jobs=4).fit(
            [list(c.values()) for c in clues], right)

    def judge(asked: list[Pair]) -> list[Names]:
        out: list[Names] = [set() for _ in asked]
        for kind, model in models.items():
            for stem in STEMS if kind in STEM_TYPES else (None,):
                x = [list((p["stems"][stem] if stem else p["with_stems"]).values()) for p in asked]
                for names, chance in zip(out, model.predict_proba(x)[:, 1], strict=True):
                    if chance > SURE:
                        names.add(f"{kind}:{stem}" if stem else kind)
        return out
    return judge


def table_of(pairs: list[Pair]) -> np.ndarray:
    return np.array([list(difference_clues(p["with_stems"], p["stems"]).values()) for p in pairs])


def fit_anomaly(pairs: list[Pair], method: str) -> Unusual:
    harmless = [p for p in pairs if kind_of(p) == "harmless"]
    return fit_unusual(method, table_of(harmless), np.array([p["song"] for p in harmless]))


def fit_yes_no(pairs: list[Pair]) -> Callable[[list[Pair]], np.ndarray]:
    """Learns changed against harmless from examples of both, and cannot say what was changed."""
    model = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=5000))
    model.fit(table_of(pairs), [kind_of(p) != "harmless" for p in pairs])
    return lambda asked: model.predict(table_of(asked))


def write_changed_rule() -> None:
    """Saves the yes or no model for changed.py, as weights for the plain clues."""
    pairs = load_pairs("tune") + load_pairs("tune-extra")
    clues = [difference_clues(p["with_stems"], p["stems"]) for p in pairs]
    rule = fit_rule(clues, np.array([kind_of(p) != "harmless" for p in pairs]), class_weight="balanced")
    CHANGED_RULE.write_text(json.dumps(rule, indent=1) + "\n", encoding="utf-8")


def share(ok: list[bool] | list[int], songs: list[str]) -> tuple[float, float, float]:
    """With a 95 % range from drawing the songs again and again."""
    values = {s: np.array([o for o, name in zip(ok, songs, strict=True) if name == s]) for s in sorted(set(songs))}
    rng, names = np.random.default_rng(0), list(values)
    draws = [np.concatenate([values[names[i]] for i in rng.integers(0, len(names), len(names))]).mean() for _ in range(RESAMPLES)]
    low, high = np.percentile(draws, [2.5, 97.5])
    return round(float(np.mean(ok)), 4), round(float(low), 4), round(float(high), 4)


def choose() -> None:
    """Every answer comes from songs that the approach has not seen."""
    known, extra = load_pairs("tune"), load_pairs("tune-extra")
    pairs = known + extra
    songs = np.array([p["song"] for p in pairs])
    folds = [np.isin(songs, np.unique(songs)[i::FOLDS]) for i in range(FOLDS)]
    rows = []
    kinds = np.array([kind_of(p) for p in pairs])
    x = table_of(pairs)
    for method in METHODS:
        flagged = np.zeros(len(pairs), dtype=bool)
        for out in folds:
            flagged[out] = fit_anomaly([p for p, o in zip(pairs, out, strict=True) if not o], method).flags(x[out])
        rows.append({"approach": f"anomaly: {method}", "changes_noticed": round(float(flagged[kinds == "changed"].mean()), 4),
                     "false_alarms": round(float(flagged[kinds == "harmless"].mean()), 4), "exactly_right": ""})
    flagged = np.zeros(len(pairs), dtype=bool)
    for out in folds:
        judge_all = fit_yes_no([p for p, o in zip(pairs, out, strict=True) if not o])
        flagged[out] = judge_all([p for p, o in zip(pairs, out, strict=True) if o])
    rows.append({"approach": "learned yes or no", "changes_noticed": round(float(flagged[kinds == "changed"].mean()), 4),
                 "false_alarms": round(float(flagged[kinds == "harmless"].mean()), 4), "exactly_right": ""})
    for name, fit in (("rules", fit_rules), ("logistic regression", fit_regression), ("random forest", fit_forest)):
        found: list[Names] = [set() for _ in pairs]
        for out in folds:
            judge = fit([p for p, o in zip(known, out[:len(known)], strict=True) if not o])
            asked = [i for i in np.flatnonzero(out)]
            told = judge([pairs[i] for i in asked]) if name == "random forest" else [judge(pairs[i]) for i in asked]
            for i, names in zip(asked, told, strict=True):
                found[i] = names
        said = np.array([bool(f) for f in found])
        rows.append({"approach": name, "changes_noticed": round(float(said[kinds == "changed"].mean()), 4),
                     "false_alarms": round(float(said[kinds == "harmless"].mean()), 4),
                     "exactly_right": round(float(np.mean([f == true_names(p) for f, p in zip(found, known, strict=False)])), 4)})
    write_csv(RESULTS / "approaches_tuning.csv", rows)
    print(*rows, sep="\n")


def audio_of(pair: Pair, version: str) -> Path:
    return HISTORIES / str(pair["split"]) / str(pair["song"]) / f"{version}.flac"


def key(row: dict) -> str:
    return f"{row['song']}|{row['version']}"


def ask_detector() -> None:
    """Also notes which files hold exactly the same samples, the answer of a plain file comparison."""
    detector = Detector(WEIGHTS / "v3" / "mixauditor-v3.pt", device="cuda")
    parents = {(split, f.parent.name, v["id"]): v["parent"] for split in ("check", "check-extra")
               for f in (HISTORIES / split).glob("*/history.json") for v in json.loads(f.read_text(encoding="utf-8"))["versions"]}
    out = {}
    for pair in load_pairs("check") + load_pairs("check-extra"):
        new = audio_of(pair, str(pair["version"]))
        old = audio_of(pair, parents[pair["split"], pair["song"], pair["version"]])
        y, _ = librosa.load(new, sr=SR, mono=True)
        _, probs = detector.segment_probs(y)
        found = detected_edits(file_probabilities(probs.tolist(), detector.multi_label), detector.classes, THRESHOLD,
                               detector.multi_label)
        out[key(pair)] = {"found": found, "same_samples": np.array_equal(sf.read(old)[0], sf.read(new)[0])}
    ANSWERS.mkdir(parents=True, exist_ok=True)
    DETECTOR.write_text(json.dumps(out, indent=1), encoding="utf-8")


def ask_llm(group: str, model: str, url: str, prompt: str) -> None:
    """Every report of a group; `tune-sample` is a third of the tuning songs, for writing the prompts."""
    tuning = [r for g in ("tune", "tune-rest") for r in load_reports(g)]
    songs = sorted({r["song"] for r in tuning})
    # every example is of another song, and none of them is in the sample
    solved = [next(r for r in tuning if (r["song"], r["version"]) == (songs[3 * i + 1 if i < 6 else 2], v)) for i, v in enumerate(SOLVED)]
    if group == "tune-sample":
        reports = [r for r in tuning if r["song"] in songs[::3]]
    else:
        reports = [r for g in ("check", "branches", "check-rest", "extra") for r in load_reports(g)]
    settings = LlmSettings(url, model, 300)
    with ThreadPoolExecutor(AT_ONCE) as pool:
        answers = list(pool.map(lambda r: name_changes(r["report"], settings, prompt, solved), reports))
    ANSWERS.mkdir(parents=True, exist_ok=True)
    rows = [{"song": r["song"], "version": r["version"], "true": sorted(true_names(r))} | a
            for r, a in zip(reports, answers, strict=True)]
    name = f"{group}__{model.replace(':', '_')}__{prompt.replace(' ', '-')}.json"
    (ANSWERS / name).write_text(json.dumps(rows, indent=1), encoding="utf-8")
    known = [r for r in rows if r["version"].startswith("v")]
    print(name, f"exactly right {np.mean([r['found'] == r['true'] for r in known]):.3f} of {len(known)},",
          f"{sum('error' in r for r in rows)} errors, median {np.median([r.get('seconds', 0) for r in rows]):.2f} s,",
          f"{np.median([r.get('tokens_in', 0) for r in rows]):.0f} tokens in")


def exactness(found: list[Names], pairs: list[Pair]) -> dict[str, object]:
    """How often the list of changes is exactly right, and how correct and complete the single claims are."""
    right = [true_names(p) for p in pairs]
    value, low, high = share([f == t for f, t in zip(found, right, strict=True)], [str(p["song"]) for p in pairs])
    both = sum(len(f & t) for f, t in zip(found, right, strict=True))
    said, true = sum(map(len, found)), sum(map(len, right))
    return {"exactly_right": value, "low": low, "high": high,
            "types_exactly_right": round(float(np.mean([_types(f) == _types(t) for f, t in zip(found, right, strict=True)])), 4),
            "changes": true, "said": said, "said_and_true": both,
            "correct": round(both / max(said, 1), 4), "complete": round(both / true, 4)}


def _types(names: Names) -> Names:
    return {n.split(":")[0] for n in names}


def check_answers() -> tuple[list[Pair], dict[str, list[Names]], dict[str, np.ndarray]]:
    """All pairs of the check songs, the names each approach gives, and what the approaches without names flag."""
    learn, extra = load_pairs("tune"), load_pairs("tune-extra")
    pairs = load_pairs("check") + load_pairs("check-extra")
    rules, saved = fit_rules(learn), json.loads(RULES.read_text(encoding="utf-8"))["with_stems"]
    regression = named_by(lambda kind, clues: probability(saved[kind], clues) > SURE)  # the program at that time: one set of rules
    names = {"rules": [rules(p) for p in pairs], "logistic regression": [regression(p) for p in pairs],
             "random forest": fit_forest(learn)(pairs)}
    for file in sorted(ANSWERS.glob("all__*.json")):
        found = {key(r): set(r["found"]) for r in json.loads(file.read_text(encoding="utf-8"))}
        names[f"{ALONE}, {file.stem.split('__')[1]}"] = [found[key(p)] for p in pairs]
    detector = json.loads(DETECTOR.read_text(encoding="utf-8"))
    flags = {"any difference in the samples": np.array([not detector[key(p)]["same_samples"] for p in pairs]),
             "anomaly detection": fit_anomaly(learn + extra, UNUSUAL).flags(table_of(pairs)),
             "learned yes or no": fit_yes_no(learn + extra)(pairs),
             "detector v3, without the old version": np.array([bool(detector[key(p)]["found"]) for p in pairs])}
    # added after the first look at the results: naming where possible, and "something else" where not
    flags["regression, then yes or no"] = flags["learned yes or no"] | np.array([bool(n) for n in names["logistic regression"]])
    return pairs, names, flags


def amount_of(fact: Fact) -> float | None:
    """The amount a sentence gives, with its sign."""
    if fact.type == "part_replaced" and len(fact.numbers) > 1:
        return fact.numbers[1].value - fact.numbers[0].value
    return abs(fact.numbers[0].value) * (1 if fact.type == "cut" else fact.direction) if fact.numbers else None


def true_amount(change: dict) -> float:
    value = float(str(change["amount"]).split()[-1])  # an equaliser is written as "treble +4.5"
    return 100 * (value - 1) if change["type"] == "tempo" else value


def text_against_truth() -> list[dict[str, object]]:
    """The texts of describe.py against the true changes: before and after a rejected sentence is replaced."""
    rows = []
    for file in sorted(TEXTS.glob("check__*.json")):
        model = file.stem.split("__")[1]
        written = {key(r): r for f in (file, TEXTS / f"branches__{model}.json") for r in json.loads(f.read_text(encoding="utf-8"))}
        for form in ("only sentences of the model", "complete text"):
            found, pairs, amounts = [], [], []
            for r in (r for g in ("check", "branches", "check-rest") for r in load_reports(g)):
                facts = facts_of(r["report"])
                passed = stated(sentences_of(written.get(key(r), {})), facts)
                told = [f for f in facts if f.type != "loudness" and (form == "complete text" or f.id in passed)]
                by_name = {f.type + (f":{f.stem}" if f.stem else ""): f for f in told}
                found.append(set(by_name))
                pairs.append(r)
                for c in r["true"]:
                    fact = by_name.get(c["type"] + (f":{c['stem']}" if c["stem"] else ""))
                    if c["type"] in CLOSE and fact and (amount := amount_of(fact)) is not None:
                        amounts.append(abs(amount - true_amount(c)) <= CLOSE[c["type"]])
            rows.append({"model": model, "text": form, **exactness(found, pairs), "amounts": len(amounts),
                         "amounts_close": round(float(np.mean(amounts)), 4)})
    return rows


def prompts() -> list[dict[str, object]]:
    """The prompts of llm_alone.py on seven tuning songs."""
    rows = []
    for file in sorted(ANSWERS.glob("tune-sample__*.json")):
        _, model, prompt = file.stem.split("__")
        answers = json.loads(file.read_text(encoding="utf-8"))
        rows.append({"model": model, "prompt": prompt, "pairs": len(answers),
                     "exactly_right": round(float(np.mean([a["found"] == a["true"] for a in answers])), 4),
                     **{f"median_{k}": round(float(np.median([a[k] for a in answers])), 2) for k in ("seconds", "tokens_in", "tokens_out")}})
    return rows


def differences(names: dict[str, list[Names]], pairs: list[Pair]) -> list[dict[str, object]]:
    """How many more pairs the program gets exactly right than each other approach, on the same drawn songs."""
    right = {n: [f == true_names(p) for f, p in zip(found, pairs, strict=True)] for n, found in names.items()}
    ours, songs = right["logistic regression"], [str(p["song"]) for p in pairs]
    rows = []
    for name, theirs in right.items():
        if name != "logistic regression":
            value, low, high = share([int(a) - int(b) for a, b in zip(ours, theirs, strict=True)], songs)
            rows.append({"approach": name, "regression_is_better_by": value, "low": low, "high": high})
    return rows


def anomaly_kinds(pairs: list[Pair]) -> list[dict[str, object]]:
    """All kinds of anomaly detection on the check songs, a second look after `choose` had picked one.

    The rank score does not depend on the limit: the chance that a changed pair looks more unusual than a harmless one."""
    learn, x = load_pairs("tune") + load_pairs("tune-extra"), table_of(pairs)
    harmless = np.array([kind_of(p) == "harmless" for p in pairs])
    rows = []
    for method in METHODS:
        model = fit_anomaly(learn, method)
        unusual = model.score(x)
        rows.append({"method": method, "rank_score": round(ranked_above(unusual[~harmless], unusual[harmless]), 4),
                     "changes_noticed": round(float((unusual[~harmless] > model.limit).mean()), 4),
                     "false_alarms": round(float((unusual[harmless] > model.limit).mean()), 4)})
    return rows


def score() -> None:
    pairs, names, flags = check_answers()
    known = [i for i, p in enumerate(pairs) if p["split"] == "check"]
    kinds, songs = np.array([kind_of(p) for p in pairs]), np.array([p["song"] for p in pairs])
    told = {n: np.array([bool(f) for f in found]) for n, found in names.items()} | flags
    noticed = []
    for name, flagged in told.items():
        groups = {k: kinds == k for k in ("changed", "unknown", "harmless")}
        groups |= {v: np.array([p["version"] == v for p in pairs]) for v in sorted({str(pairs[i]["version"]) for i in range(len(pairs))})}
        for group, here in groups.items():
            value, low, high = share(list(flagged[here]), list(songs[here]))
            noticed.append({"approach": name, "group": group, "pairs": int(here.sum()), "flagged": value, "low": low, "high": high})
    named = [{"approach": n, **exactness([found[i] for i in known], [pairs[i] for i in known])} for n, found in names.items()]
    by_type = []
    for name, found in names.items():
        for kind in SCOPES:
            has = [kind in _types(true_names(pairs[i])) for i in known]
            said = [kind in _types(found[i]) for i in known]
            by_type.append({"approach": name, "type": kind, "pairs": sum(has), "found": sum(h and s for h, s in zip(has, said, strict=True)),
                            "wrongly_said": sum(s and not h for h, s in zip(has, said, strict=True))})
    per_pair = [{"song": p["song"], "version": p["version"], "true": "; ".join(sorted(true_names(p))),
                 **{n: "; ".join(sorted(found[i])) for n, found in names.items()}, **{n: int(f[i]) for n, f in flags.items()}}
                for i, p in enumerate(pairs)]
    texts, kinds_of_anomaly = text_against_truth(), anomaly_kinds(pairs)
    better = differences({n: [found[i] for i in known] for n, found in names.items()}, [pairs[i] for i in known])
    for file, rows in (("noticed", noticed), ("named", named), ("types", by_type), ("pairs", per_pair), ("text", texts),
                       ("differences", better), ("anomaly", kinds_of_anomaly), ("prompts", prompts())):
        write_csv(RESULTS / f"approaches_{file}.csv", rows)
    print(*(r for r in noticed if r["group"] in ("changed", "unknown", "harmless")), *named, *texts, *better, *kinds_of_anomaly, sep="\n")


def speed() -> None:
    """Seconds per pair of two 40 s versions. The first pair warms everything up and is not counted."""
    pairs = [p for p in load_pairs("check") if p["version"] in ("v3-gain", "v3-stem-eq")][:TIMED_PAIRS + 1]
    learn = load_pairs("tune")
    judges = {"rules": fit_rules(learn), "logistic regression": fit_regression(learn)}
    anomaly = fit_anomaly(learn + load_pairs("tune-extra"), UNUSUAL)
    detector = {d: Detector(WEIGHTS / "v3" / "mixauditor-v3.pt", device=d) for d in ("cpu", "cuda")}
    times: dict[str, list[float]] = {}

    def timed(step: str, work: Callable[[], object]) -> object:
        start = time.perf_counter()
        out = work()
        times.setdefault(step, []).append(time.perf_counter() - start)
        return out

    def one(pair: Pair) -> None:
        old, new = (sf.read(audio_of(pair, v), dtype="float32")[0] for v in (FULL_MIX, str(pair["version"])))
        before, after = timed("separate both versions (graphics card)", lambda: (tables(old), tables(new)))
        small = [librosa.resample(y, orig_sr=measures.SR, target_sr=COMPARE_SR) for y in (old, new)]
        lined_up = timed("line up", lambda: compare_aligned(*small))
        timed("measure", lambda: analyse(before, after, *lined_up))
        for name, judge in judges.items():
            timed(f"name: {name}", partial(judge, pair))
        timed("anomaly detection", lambda: anomaly.flags(table_of([pair])))
        y = librosa.resample(new, orig_sr=measures.SR, target_sr=SR)
        for device, model in detector.items():
            timed(f"detector v3 ({device})", partial(model.segment_probs, y))

    for pair in pairs:
        one(pair)
    rows = [{"step": step, "pairs": len(v) - 1, "median_seconds": round(float(np.median(v[1:])), 4),
             "slowest_seconds": round(max(v[1:]), 4)} for step, v in times.items()]
    write_csv(RESULTS / "approaches_speed.csv", rows)
    print(*rows, sep="\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("choose", "detector", "llm", "speed", "score", "rule"))
    ap.add_argument("rest", nargs="*", help="for llm: tune-sample or all, the model, the address, the prompt")
    a = ap.parse_args()
    if a.step == "llm":
        ask_llm(*a.rest)
    else:
        {"choose": choose, "detector": ask_detector, "speed": speed, "score": score, "rule": write_changed_rule}[a.step]()


if __name__ == "__main__":
    main()
