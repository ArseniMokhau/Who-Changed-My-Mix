"""Audacity for the additional tests: any effect of the program, and no leftovers after closing it."""

import re
import time
from pathlib import Path
from types import TracebackType
from typing import Self

from experiments.audacity import PROGRAM, Audacity

SETTINGS = Path(PROGRAM).parent / "Portable Settings" / "audacity.cfg"
PROJECT = re.compile(r"^\d+=(.*\.aup3unsaved)$", re.MULTILINE)
TRIES = 20


def remove(path: Path) -> None:
    """Windows keeps the files of a stopped program locked for a moment."""
    for _ in range(TRIES):
        try:
            path.unlink(missing_ok=True)
            return
        except PermissionError:
            time.sleep(1)


class AudacityEffects(Audacity):
    """After a hard stop Audacity asks at the next start whether to recover the empty project, and the script waits for
    ever. So the project of this run is removed. Projects of somebody else are left alone, and the script stops."""

    def __enter__(self) -> Self:
        if left := PROJECT.findall(SETTINGS.read_text(encoding="utf-8")):
            raise RuntimeError(f"Audacity has unsaved projects from before, please open it and decide about them: {left}")
        return super().__enter__()

    def __exit__(self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None) -> None:
        super().__exit__(kind, error, trace)
        self.program.wait()
        text = SETTINGS.read_text(encoding="utf-8")
        for name in PROJECT.findall(text):
            path = Path(name.replace("\\\\", "\\"))
            for part in ("", "-shm", "-wal"):
                remove(path.with_name(path.name + part))
        SETTINGS.write_text(PROJECT.sub("", text), encoding="utf-8")

    def apply(self, source: Path, effect: str, out: Path) -> None:
        """Audacity writes 16-bit files with its default dither."""
        out.parent.mkdir(parents=True, exist_ok=True)
        for command in (f'Import2: Filename="{source.as_posix()}"', "SelectAll:", effect,
                        f'Export2: Filename="{out.as_posix()}" NumChannels=1', "SelectAll:", "RemoveTracks:"):
            self.do(command)
