"""A4: does the detector also find edits by engines that work in another way than those it was tested on?

Usage:  python -m article.engines make [--trial]
        python -m article.engines repeat
        python -m article.engines answer
        python -m article.engines score

make    edits the 100 excerpts of the final test with Audacity's SBSMS and with Signalsmith Stretch
repeat  checks this script: files of the old final test, made again, must get the saved scores from every method
answer  lets the six methods answer once
score   writes the table, next to the two held-out tools of the final test"""

import argparse
import csv
import json
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import joblib
import numpy as np
import soundfile as sf

import experiments.history.v5_engines.engines  # noqa: F401  registers Signalsmith Stretch as a tool
from analysis_result import detected_edits, file_probabilities
from article.audacity import AudacityEffects
from article.common import DRAWS, RESULTS, SEED
from detector import THRESHOLD, Detector, calibrate, segment_starts
from edits import HEADROOM, SOURCE_SR, Step, apply_steps, to_model_rate
from experiments.audacity import effect
from experiments.baselines import RULE_CLASSES, _segment, rule_features, segment_features, to_unit
from experiments.build_testsets import FINAL
from experiments.compare_histories import write_csv
from experiments.final import METHODS, Answers, is_clean, read_seeds
from experiments.paths import FINAL_DATA, JOBS, V1_WEIGHTS, V3_POOLS, WEIGHTS
from experiments.ranking import ranked_above
from experiments.summarise import Row
from model import EDITS, SEGMENT_LEN, SR
from train import choose_thresholds

FILES = FINAL_DATA / "engines"
ANSWERS = RESULTS / "engines_predictions"
STEPS = [("time_stretch", r) for r in (0.8, 0.9, 1.1, 1.25)] + [("pitch_shift", s) for s in (-4, -2, 2, 4)]
SBSMS, SIGNALSMITH = "audacity_sbsms", "signalsmith"
ENGINES = (SBSMS, SIGNALSMITH)
NETWORKS = {"v1": V1_WEIGHTS, **{f"v2_seed{s}": WEIGHTS / "v2" / f"seed{s}.pt" for s in (0, 1, 2)},
            **{f"v3_seed{s}": WEIGHTS / "v3" / f"worker_seed{s}.pt" for s in (0, 1, 2)}}
SIMPLE = ("rules", "svm", "forest")
FALSE_ALARMS = (0.01, 0.05)
REPEATED_SONGS = 2


def condition(kind: str, amount: float, tool: str) -> str:
    return f"{kind} {amount} {tool}"


def file_of(row: Row) -> Path:
    return FILES / row["condition"].replace(" ", "_") / f"{row['song']}.wav"


def songs() -> list[str]:
    return sorted(p.stem for p in (FINAL.exports / "excerpts").glob("*.wav"))


def wanted(names: list[str]) -> list[Row]:
    return [{"set": "engines", "condition": condition(kind, amount, tool), "song": song, "edits": kind}
            for song in names for tool in ENGINES for kind, amount in STEPS]


def save(out: Path, y: np.ndarray) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(out, to_model_rate(y), SR, subtype="FLOAT")


def excerpt_file(song: str) -> Path:
    return FINAL.exports / "excerpts" / f"{song}.wav"


def signalsmith_song(song: str) -> None:
    y = sf.read(excerpt_file(song), dtype="float32")[0] / HEADROOM
    for kind, amount in STEPS:
        save(file_of({"condition": condition(kind, amount, SIGNALSMITH), "song": song}),
             apply_steps(y, SOURCE_SR, [Step(kind, amount, SIGNALSMITH)]))


def make(names: list[str]) -> None:
    with ProcessPoolExecutor(3) as pool:  # few, because other jobs run at the same time
        list(pool.map(signalsmith_song, names))
    exported = FILES / "exported.wav"
    with AudacityEffects() as program:
        for song in names:
            for kind, amount in STEPS:
                out = file_of({"condition": condition(kind, amount, SBSMS), "song": song})
                if not out.exists():
                    program.apply(excerpt_file(song), effect(Step(kind, amount, "audacity")).replace("SBSMS=0", "SBSMS=1"), exported)
                    save(out, sf.read(exported, dtype="float32")[0] / HEADROOM)
            print(song, flush=True)


def features_of(y: np.ndarray, features: Callable[[np.ndarray], np.ndarray]) -> np.ndarray:
    """As in experiments/baselines.py."""
    y = (np.clip(np.pad(y, (0, max(0, SEGMENT_LEN - len(y)))), -1, 1) * 32767).astype(np.int16)
    return np.stack([_segment(y[s:s + SEGMENT_LEN], features) for s in segment_starts(len(y), SEGMENT_LEN)])


def both_features(file: Path) -> tuple[np.ndarray, np.ndarray]:
    y = sf.read(file, dtype="float32")[0]
    return features_of(y, rule_features), features_of(y, segment_features)


def simple_probs(method: str, tests: list[np.ndarray]) -> list[np.ndarray]:
    """The fitted method and the thresholds of the final test (experiments/baselines.py)."""
    lengths = np.cumsum([len(t) for t in tests])[:-1]
    stacked = np.concatenate(tests)
    clean = np.load(V3_POOLS / f"calibration.{'rule' if method == 'rules' else 'segment'}_features.npy")
    if method != "rules":
        models = joblib.load(V3_POOLS / f"{method}.joblib")

        def ask(rows: np.ndarray) -> np.ndarray:
            return np.column_stack([m.decision_function(rows) if method == "svm" else m.predict_proba(rows)[:, 1] for m in models])

        clean, stacked = ask(clean), ask(stacked)
    thresholds = choose_thresholds(np.clip(to_unit(clean, clean), 1e-9, 1 - 1e-9))
    p = np.clip(to_unit(stacked, clean), 1e-9, 1 - 1e-9)
    edits = calibrate(np.log(p / (1 - p)), thresholds)
    return np.split(np.column_stack([1 - edits.max(axis=1), edits]), lengths)


def answers(rows: list[Row], files: list[Path]) -> dict[str, list[Row]]:
    """Every method once, in the form of the saved answers of the final test."""
    out: dict[str, list[Row]] = {}

    def add(name: str, classes: list[str], probs: list[np.ndarray], multi_label: bool) -> None:
        means = [file_probabilities(p.tolist(), multi_label) for p in probs]
        out[name] = [{**row, "score": str(round(1 - mean[0], 5)), "found": "|".join(detected_edits(mean, classes, THRESHOLD, multi_label))}
                     for row, mean in zip(rows, means, strict=True)]

    with ProcessPoolExecutor(JOBS) as pool:
        rule_rows, segment_rows = zip(*pool.map(both_features, files, chunksize=8), strict=True)
    add("rules", RULE_CLASSES, simple_probs("rules", list(rule_rows)), True)
    for method in ("svm", "forest"):
        add(method, ["original", *EDITS], simple_probs(method, list(segment_rows)), True)
    sounds = [sf.read(f, dtype="float32")[0] for f in files]
    for name, weights in NETWORKS.items():
        detector = Detector(weights, "cuda")
        add(name, detector.classes, [detector.segment_probs(y)[1] for y in sounds], detector.multi_label)
        print(name, flush=True)
    return out


def repeat() -> None:
    """Audacity's old exports are still there, and SoX makes the same file every time."""
    names, rows, files = songs()[:REPEATED_SONGS], [], []
    for song in names:
        y = sf.read(excerpt_file(song), dtype="float32")[0] / HEADROOM
        for name, kind, step in (("time_stretch 0.8 sox", "time_stretch", Step("time_stretch", 0.8, "sox")),
                                 ("pitch_shift 3 sox", "pitch_shift", Step("pitch_shift", 3, "sox")),
                                 ("time_stretch 1.25 audacity", "time_stretch", None), ("export", "", None)):
            row = {"set": "repeat", "condition": name, "song": song, "edits": kind}
            sound = apply_steps(y, SOURCE_SR, [step]) if step else \
                sf.read(FINAL.exports / name.replace(" ", "_") / f"{song}.wav", dtype="float32")[0] / HEADROOM
            save(file_of(row), sound)
            rows.append(row)
            files.append(file_of(row))
    table = []
    for name, got in answers(rows, files).items():
        method, _, seed = name.partition("_seed")
        saved = {(r["condition"], r["song"]): r for r in read_seeds(method)[int(seed or 0)]}
        apart = [abs(float(r["score"]) - float(saved[r["condition"], r["song"]]["score"])) for r in got]
        same = sum(r["found"] == saved[r["condition"], r["song"]]["found"] for r in got)
        table.append({"method": name, "files": len(got), "same_answer": same, "largest_score_difference": round(max(apart), 5)})
    write_csv(RESULTS / "engines_repeated.csv", table)
    print(*table, sep="\n")


def answer() -> None:
    if ANSWERS.exists():
        raise SystemExit("The methods have answered already.")
    rows = wanted(songs())
    got = answers(rows, [file_of(r) for r in rows])
    ANSWERS.mkdir(parents=True)
    for name, said in got.items():
        write_csv(ANSWERS / f"{name}.csv", said)


def new_answers(method: str) -> list[list[Row]]:
    files = sorted(ANSWERS.glob(f"{method}_seed*.csv")) or [ANSWERS / f"{method}.csv"]
    return [list(csv.DictReader(f.open(encoding="utf-8"))) for f in files]


def tool_of(row: Row) -> str:
    """The four engines that are compared; an empty text for all other files of the final test."""
    if row["set"] == "engines":
        return row["condition"].split()[-1]
    tool = row["condition"].split()[-1]
    old = row["set"] in ("tools", "audacity") and tool in ("sox", "audacity") and row["edits"] in ("time_stretch", "pitch_shift")
    return tool if old else ""


def prepare(rows: list[Row]) -> Answers:
    tools = np.array([tool_of(r) for r in rows])
    kinds = np.array([r["edits"] for r in rows])
    groups = {}
    for tool in ("sox", "audacity", *ENGINES):
        groups[tool, "tempo and pitch"] = np.flatnonzero(tools == tool)
        for kind, name in (("time_stretch", "tempo"), ("pitch_shift", "pitch")):
            groups[tool, name] = np.flatnonzero((tools == tool) & (kinds == kind))
    return Answers(score=np.array([float(r["score"]) for r in rows]), found=np.array([r["found"] != "" for r in rows]),
                   right=np.array([set(r["found"].split("|")) == set(r["edits"].split("|")) for r in rows]),
                   clean=np.flatnonzero([is_clean(r) for r in rows]), groups=groups)


def share_found(edited: np.ndarray, unedited: np.ndarray, allowed: float, edited_weights: np.ndarray, unedited_weights: np.ndarray) -> float:
    """The share of edited files above the lowest score that at most the allowed share of unedited files exceeds."""
    order = np.argsort(-unedited)
    above = np.cumsum(unedited_weights[order]) / unedited_weights.sum()  # flagged when the limit lies just below this file
    limit = unedited[order][np.searchsorted(above, allowed, side="right")]
    return float(np.average(edited > limit, weights=edited_weights))


def measures(a: Answers, weights: np.ndarray) -> np.ndarray:
    """One row per group: rank score, flagged, right edits, and the share found at every rate of false alarms."""
    clean, clean_weights = a.score[a.clean], weights[a.clean]
    return np.array([[ranked_above(a.score[m], clean, weights[m], clean_weights), np.average(a.found[m], weights=weights[m]),
                      np.average(a.right[m], weights=weights[m]),
                      *(share_found(a.score[m], clean, rate, weights[m], clean_weights) for rate in FALSE_ALARMS)]
                     for m in a.groups.values()])


def differences(groups: list[dict], names: tuple[str, ...], value: np.ndarray, draws: np.ndarray) -> list[dict]:
    """Every draw has the same songs for both models. Added after the answers were seen."""
    low, high = np.percentile(draws, [2.5, 97.5], axis=0)
    return [group | {k: v for j, name in enumerate(names) for k, v in ((name, round(value[i, j], 4)), (f"{name}_low95", round(low[i, j], 4)),
                                                                       (f"{name}_high95", round(high[i, j], 4)))}
            for i, group in enumerate(groups)]


def score() -> None:
    names = ("rank", "flagged", "right_edits", *(f"found_at_{100 * rate:.0f}_percent_false_alarms" for rate in FALSE_ALARMS))
    table, whole, drawn = [], {}, {}
    for method in METHODS:
        rows = [old + new for old, new in zip(read_seeds(method), new_answers(method), strict=True)]
        seeds = [prepare(r) for r in rows]
        which, index = np.unique([r["song"] for r in rows[0]], return_inverse=True)
        value = np.mean([measures(a, np.ones(len(index))) for a in seeds], axis=0)
        rng = np.random.default_rng(SEED)
        draws = []
        for _ in range(DRAWS):
            weights = np.bincount(rng.integers(0, len(which), len(which)), minlength=len(which))[index].astype(float)
            draws.append(np.mean([measures(a, weights) for a in seeds], axis=0))
        whole[method], drawn[method] = value, np.array(draws)
        low, high = np.percentile(draws, [2.5, 97.5], axis=0)
        for i, ((tool, edits), files) in enumerate(seeds[0].groups.items()):
            line = {"method": method, "seeds": len(seeds), "engine": tool, "edits": edits, "songs": len(which), "files": len(files)}
            for j, name in enumerate(names):
                line |= {name: round(value[i, j], 4), f"{name}_low95": round(low[i, j], 4), f"{name}_high95": round(high[i, j], 4)}
            table.append(line)
        print(json.dumps([{k: r[k] for k in ("method", "engine", "edits", *names)} for r in table if r["method"] == method], indent=0))
    write_csv(RESULTS / "engines_summary.csv", table)
    groups = [{k: r[k] for k in ("engine", "edits")} for r in table if r["method"] == "v3"]
    write_csv(RESULTS / "engines_v3_minus_v2.csv", differences(groups, names, whole["v3"] - whole["v2"], drawn["v3"] - drawn["v2"]))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("make", "repeat", "answer", "score"))
    ap.add_argument("--trial", action="store_true")
    a = ap.parse_args()
    if a.step == "make":
        make(songs()[:REPEATED_SONGS if a.trial else None])
    else:
        {"repeat": repeat, "answer": answer, "score": score}[a.step]()


if __name__ == "__main__":
    main()
