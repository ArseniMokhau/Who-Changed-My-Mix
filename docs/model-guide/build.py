"""Builds docs/model-guide.pdf from the HTML chapters in this folder, in file-name order.

Usage:  python docs/model-guide/build.py

To document a new change, add a "Change N" section to 3-changes.html and run this again.
The PDF is printed by Microsoft Edge or Google Chrome."""

import re
import subprocess
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "model-guide.pdf"
BROWSERS = (
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
)


def main() -> None:
    body = "\n".join(p.read_text(encoding="utf-8") for p in sorted(HERE.glob("[0-9]-*.html")))
    titles: list[str] = []

    def number(match: re.Match[str]) -> str:
        titles.append(match[1])
        return f'<h2 id="s{len(titles)}">{len(titles)}. {match[1]}</h2>'

    body = re.sub(r"<h2>(.*?)</h2>", number, body)
    toc = "".join(f'<li><a href="#s{i}">{t}</a></li>' for i, t in enumerate(titles, 1))
    body = body.replace("<!--TOC-->", f"<ol>{toc}</ol>")
    page = HERE / "guide.html"
    page.write_text(
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>How our audio model works</title>'
        f'<link rel="stylesheet" href="guide.css"></head><body>{body}</body></html>', encoding="utf-8")
    browser = next(b for b in BROWSERS if Path(b).exists())
    OUT.unlink(missing_ok=True)
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:  # an open browser would take over the job
            subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={profile}",
                            f"--print-to-pdf={OUT}", page.as_uri()], check=True, capture_output=True, timeout=60)
            for _ in range(60):  # Edge can return before the file is written
                if OUT.exists() and OUT.stat().st_size:
                    break
                time.sleep(0.5)
    finally:
        page.unlink()
    if not OUT.exists():
        raise RuntimeError("The browser did not write the PDF.")
    print(f"{OUT} ({len(titles)} sections)")


if __name__ == "__main__":
    main()
