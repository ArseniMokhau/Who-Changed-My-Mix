from pathlib import Path
 
import librosa
import numpy as np
import torch
 
from analysis_result import model_version, summarise_segments
from model import CLASSES, SEGMENT_LEN, SR, MixAuditorModel, waveform_to_features
 
WEIGHTS = Path(__file__).parent / "weights" / "mixauditor.pt"
MAX_SEGMENTS = 20
THRESHOLD = 0.5
 
_model = None
 
 
def _load_model():
    global _model
    if _model is None:
        if not WEIGHTS.exists():
            raise FileNotFoundError(f"No trained weights at {WEIGHTS}. Run train.py first.")
        ckpt = torch.load(WEIGHTS, map_location="cpu")
        _model = MixAuditorModel()
        _model.load_state_dict(ckpt["state_dict"])
        _model.eval()
    return _model
 
 
def analyze_audio(file_path: str) -> dict:
    try:
        model = _load_model()
        y, _ = librosa.load(file_path, sr=SR, mono=True)
        if len(y) < SEGMENT_LEN:
            y = np.pad(y, (0, SEGMENT_LEN - len(y)))
 
        # evenly spaced 3 s windows across the whole track
        n = min(MAX_SEGMENTS, max(1, len(y) // SEGMENT_LEN))
        starts = np.linspace(0, len(y) - SEGMENT_LEN, n).astype(int)
        batch = torch.from_numpy(np.stack([y[s:s + SEGMENT_LEN] for s in starts]).astype(np.float32))
 
        with torch.no_grad():
            segment_probs = torch.softmax(model(waveform_to_features(batch)), dim=1).tolist()

        summary = summarise_segments(segment_probs, starts.tolist(), SR, SEGMENT_LEN, CLASSES, THRESHOLD)
        return {
            "status": "success",
            **summary,
            "model_version": model_version(WEIGHTS),
            "message": "Analysis complete.",
        }
    except Exception as ex:
        return {"status": "error", "message": str(ex)}
    