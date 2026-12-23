"""Builds the PDF guides from the HTML chapters in their folders, in file-name order.

Usage:  python docs/build_guide.py model-guide system-guide

model-guide explains the AI, system-guide everything around it. To document a new change, add a
"Change N" section to the chapter with the changes and run this again. The PDF is printed by
Microsoft Edge or Google Chrome."""

import argparse
import re
import subprocess
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BROWSERS = (
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
)


def build(folder: Path) -> None:
    out = folder.with_suffix(".pdf")
    body = "\n".join(p.read_text(encoding="utf-8") for p in sorted(folder.glob("[0-9]-*.html")))
    title = re.search(r"<h1>(.*?)</h1>", body)
    if not title:
        raise ValueError(f"No chapter with an <h1> title in {folder}.")
    titles: list[str] = []

    def number(match: re.Match[str]) -> str:
        titles.append(match[1])
        return f'<h2 id="s{len(titles)}">{len(titles)}. {match[1]}</h2>'

    body = re.sub(r"<h2>(.*?)</h2>", number, body)
    toc = "".join(f'<li><a href="#s{i}">{t}</a></li>' for i, t in enumerate(titles, 1))
    body = body.replace("<!--TOC-->", f"<ol>{toc}</ol>")
    page = folder / "guide.html"
    page.write_text(
        f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{title[1]}</title>'
        f'<link rel="stylesheet" href="../guide.css"></head><body>{body}</body></html>', encoding="utf-8")
    browser = next(b for b in BROWSERS if Path(b).exists())
    out.unlink(missing_ok=True)
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:  # an open browser would take over the job
            subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={profile}",
                            f"--print-to-pdf={out}", page.as_uri()], check=True, capture_output=True, timeout=60)
            for _ in range(60):  # Edge can return before the file is written
                if out.exists() and out.stat().st_size:
                    break
                time.sleep(0.5)
    finally:
        page.unlink()
    if not out.exists():
        raise RuntimeError("The browser did not write the PDF.")
    print(f"{out} ({len(titles)} sections)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("guides", nargs="+")
    for guide in ap.parse_args().guides:
        build(HERE / guide)


if __name__ == "__main__":
    main()
