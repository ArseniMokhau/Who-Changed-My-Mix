"""Makes edited audio with several tools. Training and every test set use these functions.

Audio is mono float32. Edits are made at the source rate (44.1 kHz) and only then brought down to
the model's rate, like a real file on its way through the worker. SoX is never used for training."""

import os
import shutil
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import librosa
import numpy as np
import pedalboard

from model import SR

SOURCE_SR = 44100
TRAIN_TOOLS = ("librosa", "pedalboard", "ffmpeg")
HELD_OUT_TOOL = "sox"
HEADROOM = 0.5  # external tools clip above 1.0, so they get a quieter signal
MIXES = {
    "gain_down": lambda: [pedalboard.Gain(-6)],
    "eq_bass": lambda: [pedalboard.LowShelfFilter(120, gain_db=6)],
    "eq_treble": lambda: [pedalboard.HighShelfFilter(6000, gain_db=-6)],
    "eq_mid": lambda: [pedalboard.PeakFilter(1500, gain_db=5, q=1.0)],
    "compression": lambda: [pedalboard.Compressor(threshold_db=-24, ratio=4, attack_ms=5, release_ms=100)],
}


@dataclass(frozen=True)
class Step:
    """One edit. `amount` is a speed ratio, semitones, a mix name, a reverb size or kbit/s."""

    kind: str
    amount: float | str
    tool: str = "librosa"


def _find_sox() -> str:
    """winget does not always put SoX on the PATH of running programs."""
    found = os.environ.get("SOX_PATH") or shutil.which("sox")
    if found:
        return found
    packages = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    for exe in packages.glob("ChrisBagwell.SoX*/sox-*/sox.exe"):
        return str(exe)
    raise FileNotFoundError("SoX was not found. Install it or set SOX_PATH.")


def _pipe(command: list[str], y: np.ndarray) -> np.ndarray:
    done = subprocess.run(command, check=False, input=(y * HEADROOM).astype(np.float32).tobytes(), capture_output=True)
    if done.returncode != 0:
        raise RuntimeError(done.stderr.decode(errors="replace"))
    return np.frombuffer(done.stdout, dtype=np.float32) / HEADROOM


def _ffmpeg(y: np.ndarray, sr: int, audio_filter: str, out_sr: int | None = None) -> np.ndarray:
    raw = ["-f", "f32le", "-ac", "1", "-ar"]
    return _pipe(["ffmpeg", "-loglevel", "error", *raw, str(sr), "-i", "-",
                  "-af", audio_filter, *raw, str(out_sr or sr), "-"], y)


def _sox(y: np.ndarray, sr: int, *effect: str) -> np.ndarray:
    raw = ["-t", "raw", "-r", str(sr), "-e", "floating-point", "-b", "32", "-c", "1"]
    return _pipe([_find_sox(), "-V1", *raw, "-", *raw, "-", *effect], y)


def time_stretch(y: np.ndarray, sr: int, rate: float, tool: str) -> np.ndarray:
    """`rate` > 1 is faster. The pitch stays."""
    if tool == "librosa":
        return librosa.effects.time_stretch(y, rate=rate)
    if tool == "pedalboard":
        return pedalboard.time_stretch(y, sr, stretch_factor=rate)[0]
    if tool == "ffmpeg":
        return _ffmpeg(y, sr, f"atempo={rate}")
    if tool == "sox":
        return _sox(y, sr, "tempo", "-m", str(rate))
    raise ValueError(f"Unknown tool {tool!r}.")


def pitch_shift(y: np.ndarray, sr: int, steps: float, tool: str) -> np.ndarray:
    """`steps` in semitones. The tempo stays."""
    if tool == "librosa":
        return librosa.effects.pitch_shift(y, sr=sr, n_steps=steps)
    if tool == "pedalboard":
        return pedalboard.time_stretch(y, sr, stretch_factor=1.0, pitch_shift_in_semitones=steps)[0]
    if tool == "ffmpeg":
        # ffmpeg has no pitch filter of its own: play faster or slower, then undo the tempo change
        played = round(sr * 2 ** (steps / 12))
        return _ffmpeg(y, sr, f"asetrate={played},aresample={sr},atempo={sr / played}")
    if tool == "sox":
        return _sox(y, sr, "pitch", str(100 * steps))
    raise ValueError(f"Unknown tool {tool!r}.")


def change_speed(y: np.ndarray, sr: int, factor: float, tool: str) -> np.ndarray:
    """Plays `factor` times faster with the pitch moving along, like a turntable."""
    played = round(sr * factor)
    if tool in ("librosa", "pedalboard"):  # pedalboard has no such effect
        return librosa.resample(y, orig_sr=played, target_sr=sr)
    if tool == "ffmpeg":
        return _ffmpeg(y, sr, f"asetrate={played},aresample={sr}")
    if tool == "sox":
        return _sox(y, sr, "speed", str(factor), "rate", "-h", str(sr))
    raise ValueError(f"Unknown tool {tool!r}.")


def add_reverb(y: np.ndarray, sr: int, room: float) -> np.ndarray:
    effect = pedalboard.Reverb(room_size=room, wet_level=0.33 * room + 0.1, dry_level=0.6)
    return pedalboard.Pedalboard([effect])(y, sr)


def encode_mp3(y: np.ndarray, sr: int, kbps: int) -> np.ndarray:
    """There and back through MP3."""
    raw = ["-f", "f32le", "-ar", str(sr), "-ac", "1"]
    mp3 = subprocess.run(
        ["ffmpeg", "-loglevel", "error", *raw, "-i", "-", "-codec:a", "libmp3lame", "-b:a", f"{kbps}k", "-f", "mp3", "-"],
        input=(y * HEADROOM).astype(np.float32).tobytes(), capture_output=True, check=True)
    wav = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "mp3", "-i", "-", *raw, "-"],
                         input=mp3.stdout, capture_output=True, check=True)
    return np.frombuffer(wav.stdout, dtype=np.float32) / HEADROOM


def apply_steps(y: np.ndarray, sr: int, steps: Sequence[Step]) -> np.ndarray:
    for step in steps:
        if step.kind == "time_stretch":
            y = time_stretch(y, sr, float(step.amount), step.tool)
        elif step.kind == "pitch_shift":
            y = pitch_shift(y, sr, float(step.amount), step.tool)
        elif step.kind == "resample":
            y = change_speed(y, sr, float(step.amount), step.tool)
        elif step.kind == "reverb":
            y = add_reverb(y, sr, float(step.amount))
        elif step.kind == "mix":
            y = pedalboard.Pedalboard(MIXES[str(step.amount)]())(y, sr)
        elif step.kind == "mp3":
            y = encode_mp3(y, sr, int(step.amount))
        else:
            raise ValueError(f"Unknown edit {step.kind!r}.")
    return np.asarray(y, dtype=np.float32)


def to_model_rate(y: np.ndarray, sr: int = SOURCE_SR) -> np.ndarray:
    """The same resampler `librosa.load` uses in the worker. v1 reacted to the resampler, so it must match."""
    return librosa.resample(y, orig_sr=sr, target_sr=SR)


def ffmpeg_to_model_rate(y: np.ndarray, sr: int = SOURCE_SR) -> np.ndarray:
    """ffmpeg's resampler, which prepared v1's training files. Only for repeating v1's first test."""
    return _ffmpeg(y, sr, "anull", out_sr=SR)
