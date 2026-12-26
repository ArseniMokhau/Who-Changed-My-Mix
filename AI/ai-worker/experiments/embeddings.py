"""Do learned sound embeddings help to name the changes? Tested on the tuning songs only, by cross-validation.

Usage:  python -m experiments.embeddings path/to/musdb18

CLAP (laion/larger_clap_music, Apache-2.0) turns every 10 s into 512 numbers that describe how the music sounds.
Two uses are tested: the distance between matching windows as an extra clue, and the difference of the
embeddings alone, without any of our own measures."""

import argparse
import json
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from transformers import ClapModel, ClapProcessor

from classify import SCOPES, SONG_TYPES
from experiments.compare_histories import FOLDS, cross_validated, load_pairs, summarise, used_songs, write_csv
from experiments.paths import HISTORIES, RESULTS

MODEL, CLAP_SR = "laion/larger_clap_music", 48000
WINDOW_SEC, STEP_SEC = 10, 5
CACHE = HISTORIES / "clap_tune.npz"


def embed(songs: list[str]) -> None:
    model, processor = ClapModel.from_pretrained(MODEL).to("cuda").eval(), ClapProcessor.from_pretrained(MODEL)
    out = {}
    for song in songs:
        folder = HISTORIES / "tune" / song
        for v in json.loads((folder / "history.json").read_text(encoding="utf-8"))["versions"]:
            y, sr = sf.read(folder / f"{v['id']}.flac", dtype="float32")
            y = librosa.resample(y, orig_sr=sr, target_sr=CLAP_SR)
            starts = range(0, len(y) - WINDOW_SEC * CLAP_SR + 1, STEP_SEC * CLAP_SR)
            inputs = processor(audio=[y[s:s + WINDOW_SEC * CLAP_SR] for s in starts], sampling_rate=CLAP_SR, return_tensors="pt")
            with torch.inference_mode():
                found = model.get_audio_features(**inputs.to("cuda")).pooler_output
            out[f"{song}|{v['id']}"] = torch.nn.functional.normalize(found, dim=-1).cpu().numpy()
    np.savez(CACHE, **out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("musdb", type=Path)
    a = ap.parse_args()
    if not CACHE.exists():
        embed(used_songs("tune", a.musdb))
    vectors = dict(np.load(CACHE))
    pairs = load_pairs("tune")
    before = summarise(cross_validated(pairs), "tune")

    differences = []
    for p in pairs:
        history = json.loads((HISTORIES / "tune" / p["song"] / "history.json").read_text(encoding="utf-8"))["versions"]
        parent = next(v["parent"] for v in history if v["id"] == p["version"])
        old, new = vectors[f"{p['song']}|{parent}"], vectors[f"{p['song']}|{p['version']}"]
        # windows at the same place of the song; the direction of a tempo change is taken from the right answer,
        # which can only make the embeddings look better
        ratio = float(np.exp(p["mix_only"]["tempo"] / 100)) if any(c["type"] == "tempo" and c["amount"] > 1 for c in p["true"]) \
            else float(np.exp(-p["mix_only"]["tempo"] / 100))
        there = np.round(ratio * np.arange(len(new))).astype(int).clip(0, len(old) - 1)
        distance = 1 - (old[there] * new).sum(axis=1)
        extra = {"clap": float(np.median(distance)), "clap_most": float(distance.max()),
                 "log_clap": float(np.log2(np.median(distance).clip(0) + 1e-3)),
                 "log_clap_most": float(np.log2(distance.max().clip(0) + 1e-3))}
        for clues in (p["with_stems"], p["mix_only"], *p["stems"].values()):
            clues.update(extra)
        differences.append(np.concatenate([(new - old[there]).mean(axis=0), np.abs(new - old[there]).mean(axis=0)]))
    after = summarise(cross_validated(pairs), "tune")

    x, songs = np.array(differences), np.array([p["song"] for p in pairs])
    names = np.unique(songs)
    alone = {}
    for kind in SCOPES:
        right = np.array([any(c["type"] == kind for c in p["true"]) for p in pairs])
        chance = np.zeros(len(pairs))
        for fold in range(FOLDS):
            out = np.isin(songs, names[fold::FOLDS])
            model = make_pipeline(StandardScaler(), LogisticRegression(C=0.01, max_iter=5000)).fit(x[~out], right[~out])
            chance[out] = model.predict_proba(x[out])[:, 1]
        alone[kind] = chance
    answers = [(p, {method: {k: v[i] for k, v in alone.items()} for method in ("with_stems", "mix_only", "simple")})
               for i, p in enumerate(pairs)]
    only = [r for r in summarise(answers, "tune") if r["method"] == "mix_only"]

    rows = [{**r, "embeddings": use} for use, part in (("none", before), ("distance as extra clue", after))
            for r in part if r["method"] != "simple"] + [{**r, "method": "clap only", "embeddings": "alone"} for r in only]
    write_csv(RESULTS / "history_embeddings.csv", rows)
    for r in rows:
        if "right" in r["what"] or r["what"] not in SONG_TYPES:
            print(f"{r['embeddings']:24}{r['method']:12}{r['what']:36}{r['share']:.3f} {r['low']} {r['high']} {r['wrongly_said']}")


if __name__ == "__main__":
    main()
