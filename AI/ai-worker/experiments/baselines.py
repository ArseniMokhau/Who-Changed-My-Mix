"""The methods without deep learning: fixed rules, an SVM and a random forest.

Usage:  python -m experiments.baselines rules|svm|forest

They use the same training clips, the same calibration clips and the same 1 % false alarm rule as v2."""

import argparse
import json
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor

import librosa
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from dataset import Pool
from detector import segment_starts
from experiments.evaluate import read_testsets, write_predictions
from experiments.paths import JOBS, POOLS, RESULTS, TESTSETS
from model import EDITS, SEGMENT_LEN, SR
from train import choose_thresholds

RULE_CLASSES = ["original", "time_stretch", "pitch_shift"]


def segment_features(y: np.ndarray) -> np.ndarray:
    """MFCC and spectral features of one 3 s segment: mean and spread over time."""
    y = y / (np.abs(y).max() + 1e-6)
    s = np.abs(librosa.stft(y, n_fft=1024, hop_length=512))
    mel = librosa.power_to_db(librosa.feature.melspectrogram(S=s**2, sr=SR, n_mels=64))
    mfcc = librosa.feature.mfcc(S=mel, n_mfcc=20)
    parts = [mfcc, librosa.feature.delta(mfcc),
             librosa.feature.spectral_centroid(S=s, sr=SR), librosa.feature.spectral_bandwidth(S=s, sr=SR),
             librosa.feature.spectral_rolloff(S=s, sr=SR), librosa.feature.spectral_flatness(S=s),
             librosa.feature.spectral_contrast(S=s, sr=SR), librosa.onset.onset_strength(S=mel, sr=SR)[None]]
    return np.concatenate([f(p, axis=1) for p in parts for f in (np.mean, np.std)]).astype(np.float32)


def rule_features(y: np.ndarray) -> np.ndarray:
    """How far the tuning is from A440 (0 to 0.5 semitone), and how smeared the drum hits are."""
    tuning = abs(float(librosa.estimate_tuning(y=y, sr=SR)))
    envelope = librosa.onset.onset_strength(y=y, sr=SR, hop_length=128)
    peaks = np.sort(envelope)[-max(1, len(envelope) // 100):]
    sharpness = float(peaks.mean() / (envelope.mean() + 1e-6))
    return np.array([-sharpness, tuning], dtype=np.float32)  # higher = more suspicious


def _segment(clip: np.ndarray, features: Callable[[np.ndarray], np.ndarray]) -> np.ndarray:
    """`clip` is int16: some features react to the rounding, so training and test audio get the same one."""
    return features(clip.astype(np.float32) / 32767)


def _test_file(args: tuple[str, Callable[[np.ndarray], np.ndarray]]) -> np.ndarray:
    import soundfile as sf

    file, features = args
    y, _ = sf.read(TESTSETS / file, dtype="float32")
    y = (np.clip(np.pad(y, (0, max(0, SEGMENT_LEN - len(y)))), -1, 1) * 32767).astype(np.int16)
    return np.stack([_segment(y[s:s + SEGMENT_LEN], features) for s in segment_starts(len(y), SEGMENT_LEN)])


def _clip(args: tuple[np.ndarray, Callable[[np.ndarray], np.ndarray]]) -> np.ndarray:
    clip, features = args
    middle = (len(clip) - SEGMENT_LEN) // 2
    return _segment(clip[middle:middle + SEGMENT_LEN], features)


def pool_features(name: str, features: Callable[[np.ndarray], np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """Computed once per pool and kept next to it."""
    cache = POOLS / f"{name}.{features.__name__}.npy"
    pool = Pool(POOLS, name)
    if not cache.exists():
        with ProcessPoolExecutor(JOBS) as ex:
            np.save(cache, np.stack(list(ex.map(_clip, ((c, features) for c in pool.clips), chunksize=64))))
    return np.load(cache), pool.y.numpy()


def test_features(features: Callable[[np.ndarray], np.ndarray]) -> list[np.ndarray]:
    cache = POOLS / f"testsets.{features.__name__}.npz"
    if not cache.exists():
        files = [r["file"] for r in read_testsets()]
        with ProcessPoolExecutor(JOBS) as ex:
            rows = list(ex.map(_test_file, ((f, features) for f in files), chunksize=16))
        np.savez(cache, *rows)
    data = np.load(cache)
    return [data[f"arr_{i}"] for i in range(len(data.files))]


def to_unit(scores: np.ndarray, clean: np.ndarray) -> np.ndarray:
    """Scores of any scale to 0-1, ordered as before, using the spread of the unedited segments."""
    z = (scores - clean.mean(axis=0)) / (clean.std(axis=0) + 1e-9)
    return 1 / (1 + np.exp(-z))


def predict(name: str, classes: list[str], clean: np.ndarray, tests: list[np.ndarray]) -> None:
    """Thresholds from the unedited validation segments, then the same file rule as v2."""
    from detector import calibrate

    unit = np.clip(to_unit(clean, clean), 1e-9, 1 - 1e-9)
    thresholds = choose_thresholds(unit)
    probs = []
    for scores in tests:
        p = np.clip(to_unit(scores, clean), 1e-9, 1 - 1e-9)
        edits = calibrate(np.log(p / (1 - p)), thresholds)
        probs.append(np.column_stack([1 - edits.max(axis=1), edits]))
    write_predictions(name, classes, probs, multi_label=True)
    (RESULTS / f"{name}_thresholds.json").write_text(json.dumps(dict(zip(classes[1:], thresholds.tolist(), strict=True)), indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("method", choices=["rules", "svm", "forest"])
    a = ap.parse_args()
    if a.method == "rules":
        predict("rules", RULE_CLASSES, pool_features("calibration", rule_features)[0], test_features(rule_features))
        return
    x, y = pool_features("train", segment_features)
    clean, _ = pool_features("calibration", segment_features)
    tests = test_features(segment_features)
    lengths = np.cumsum([len(t) for t in tests])[:-1]
    stacked = np.concatenate(tests)
    if a.method == "svm":
        def one(k: int) -> tuple[np.ndarray, np.ndarray]:
            m = make_pipeline(StandardScaler(), SVC(C=10, class_weight="balanced", cache_size=1500)).fit(x, y[:, k])
            return m.decision_function(clean), m.decision_function(stacked)
    else:
        def one(k: int) -> tuple[np.ndarray, np.ndarray]:
            m = RandomForestClassifier(400, min_samples_leaf=3, class_weight="balanced_subsample", n_jobs=3, random_state=0)
            m.fit(x, y[:, k])
            return m.predict_proba(clean)[:, 1], m.predict_proba(stacked)[:, 1]
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(len(EDITS)) as ex:
        results = list(ex.map(one, range(len(EDITS))))
    clean_scores = np.column_stack([r[0] for r in results])
    test_scores = np.split(np.column_stack([r[1] for r in results]), lengths)
    predict(a.method, ["original", *EDITS], clean_scores, test_scores)


if __name__ == "__main__":
    main()
