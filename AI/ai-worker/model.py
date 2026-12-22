from functools import cache

import torch
import torch.nn as nn
import torchaudio

SR = 22050
SEGMENT_SEC = 3.0
SEGMENT_LEN = int(SR * SEGMENT_SEC)
CLASSES = ["original", "time_stretch", "pitch_shift"]  # v1, one class per segment
EDITS = ["time_stretch", "pitch_shift", "resample", "reverb"]  # v2, one yes/no answer each


@cache
def _transforms(n_mels: int, device: torch.device) -> tuple[nn.Module, nn.Module]:
    mel = torchaudio.transforms.MelSpectrogram(sample_rate=SR, n_fft=1024, hop_length=512, n_mels=n_mels)
    return mel.to(device), torchaudio.transforms.AmplitudeToDB(top_db=80).to(device)


def waveform_to_features(wave: torch.Tensor, n_mels: int = 128) -> torch.Tensor:
    """wave: (T,) or (B, T) mono float -> (B, 1, n_mels, frames), normalised per sample."""
    if wave.dim() == 1:
        wave = wave.unsqueeze(0)
    mel, to_db = _transforms(n_mels, wave.device)
    x = to_db(mel(wave).unsqueeze(1))
    mean = x.mean(dim=(1, 2, 3), keepdim=True)
    std = x.std(dim=(1, 2, 3), keepdim=True) + 1e-6
    return (x - mean) / std


def _block(cin, cout):
    return nn.Sequential(
        nn.Conv2d(cin, cout, 3, padding=1),
        nn.BatchNorm2d(cout),
        nn.ReLU(inplace=True),
        nn.Conv2d(cout, cout, 3, padding=1),
        nn.BatchNorm2d(cout),
        nn.ReLU(inplace=True),
        nn.MaxPool2d(2),
    )


class MixAuditorModel(nn.Module):
    def __init__(self, n_classes: int = len(CLASSES)):
        super().__init__()
        self.features = nn.Sequential(_block(1, 16), _block(16, 32), _block(32, 64), _block(64, 128))
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.head = nn.Sequential(nn.Dropout(0.3), nn.Linear(128, n_classes))

    def forward(self, x):  # x: (B, 1, n_mels, frames) -> logits
        return self.head(self.pool(self.features(x)).flatten(1))
