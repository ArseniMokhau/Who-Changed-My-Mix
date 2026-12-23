"""Edits songs in the real Audacity program, through its script pipe (module mod-script-pipe, Windows).

Audacity is held out: its edits are only used in the test sets. Files leave it as most people export them,
as 16-bit WAV with its default dither."""

import os
import subprocess
import time
from pathlib import Path
from types import TracebackType
from typing import Self

from edits import Step

TOOL = "audacity"
PROGRAM = os.environ.get("AUDACITY_PATH", "D:/WCMM/audacity/app/audacity-win-3.7.9-64bit/Audacity.exe")
TO_AUDACITY, FROM_AUDACITY = r"\\.\pipe\ToSrvPipe", r"\\.\pipe\FromSrvPipe"
START_SEC = 60.0
READY_SEC = 8.0  # the pipe opens before the window is ready, and commands sent too early are lost


def effect(step: Step) -> str:
    amount = float(step.amount)
    if step.kind == "time_stretch":
        return f"ChangeTempo: Percentage={100 * (amount - 1):.4f} SBSMS=0"
    if step.kind == "pitch_shift":
        return f"ChangePitch: Percentage={100 * (2 ** (amount / 12) - 1):.4f} SBSMS=0"
    if step.kind == "resample":
        return f"ChangeSpeedAndPitch: Percentage={100 * (amount - 1):.4f}"
    raise ValueError(f"Audacity has no effect for {step.kind!r}.")


class Audacity:
    """Starts the program for the length of a `with` block."""

    def __enter__(self) -> Self:
        self.program = subprocess.Popen([PROGRAM])
        deadline = time.monotonic() + START_SEC
        while True:
            try:
                self.to = open(TO_AUDACITY, "w", newline="", encoding="utf-8")
                self.answers = open(FROM_AUDACITY, encoding="utf-8")
                time.sleep(READY_SEC)
                return self
            except OSError:
                if time.monotonic() > deadline:
                    self.program.terminate()
                    raise
                time.sleep(0.5)

    def __exit__(self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None) -> None:
        self.program.terminate()

    def do(self, command: str) -> None:
        self.to.write(command + "\r\n\0")
        self.to.flush()
        answer = []
        while (line := self.answers.readline()) != "\n" or not answer:
            if not line:
                raise RuntimeError(f"Audacity closed during {command!r}.")
            answer.append(line)
        if "finished: OK" not in answer[-1]:
            raise RuntimeError(f"{command!r}: {''.join(answer)}")

    def edit(self, source: Path, steps: list[Step], out: Path) -> None:
        for command in (f'Import2: Filename="{source.as_posix()}"', "SelectAll:", *map(effect, steps),
                        f'Export2: Filename="{out.as_posix()}" NumChannels=1', "SelectAll:", "RemoveTracks:"):
            self.do(command)
