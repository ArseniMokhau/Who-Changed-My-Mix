"""v4's own idea: two extra pictures made from the phase, which v1 to v3 throw away.

A spectrogram says how loud each frequency is. The phase says where in its cycle each frequency is. A steady tone
moves on by the same amount every step. When an editor cuts and overlaps the sound (WSOLA) or invents new phases
(phase vocoder), that steady movement breaks for a moment, even where the loudness looks normal.
Pilia et al. (2021, doi 10.1109/WIFS53200.2021.9648389) also gave the phase to their network."""

import torch

from model import waveform_to_views

N_FFT, HOP = 512, 128
FLOOR_DB = 60.0  # the phase of near silence is only noise, so quiet spots fade to zero


def phase_views(wave: torch.Tensor) -> torch.Tensor:
    """(B, T) -> (B, 2, frequencies, frames): breaks in the steady movement over time, and jumps between frequencies."""
    window = torch.hann_window(N_FFT, device=wave.device)
    spectrum = torch.stft(wave, N_FFT, HOP, window=window, return_complex=True)
    over_time = spectrum[..., 1:] * spectrum[..., :-1].conj()
    breaks = torch.angle(over_time[..., 1:] * over_time[..., :-1].conj()) / torch.pi  # 0 while a tone is steady
    breaks = torch.nn.functional.pad(breaks, (1, 1))
    between = spectrum[:, 1:] * spectrum[:, :-1].conj()
    centre = torch.exp(torch.tensor(1j * torch.pi, device=wave.device))  # a sound in the middle of the window gives 0
    jumps = torch.nn.functional.pad(torch.angle(between * centre) / torch.pi, (0, 0, 1, 0))
    level = 20 * torch.log10(spectrum.abs() + 1e-6)
    loud = ((level - level.amax(dim=(1, 2), keepdim=True)) / FLOOR_DB + 1).clamp(0, 1)
    return torch.stack([breaks * loud, jumps * loud], dim=1)


def views(wave: torch.Tensor) -> tuple[torch.Tensor]:
    return (torch.cat([waveform_to_views(wave), phase_views(wave)], dim=1),)
