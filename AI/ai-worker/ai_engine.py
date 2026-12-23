from functools import cache

import librosa

from analysis_result import model_version, summarise_segments
from detector import THRESHOLD, Detector
from model import SR
from settings import load_settings


@cache
def _load_detector() -> Detector:
    weights = load_settings().weights
    if not weights.exists():
        raise FileNotFoundError(f"No trained weights at {weights}. Run train.py or copy them there.")
    return Detector(weights)


def analyze_audio(file_path: str) -> dict:
    try:
        detector = _load_detector()
        y, _ = librosa.load(file_path, sr=SR, mono=True)
        starts, probs = detector.segment_probs(y)
        summary = summarise_segments(probs.tolist(), starts.tolist(), SR, detector.segment_len,
                                     detector.classes, THRESHOLD, detector.multi_label)
        return {
            "status": "success",
            **summary,
            "model_version": model_version(detector.weights),
            "message": "Analysis complete.",
        }
    except Exception as ex:
        return {"status": "error", "message": str(ex)}
