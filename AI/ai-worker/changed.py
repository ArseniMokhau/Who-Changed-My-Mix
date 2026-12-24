"""Was anything changed at all? A second opinion for changes that classify.py has no name for, such as hiss.

One yes/no rule over all clues, a weighted sum turned into a probability. It learned from known changes and from
harmless copies (MP3, other sample rates), so a plain copy should not alarm it. The weights are fitted by
experiments/compare_approaches.py and stored in changed_rule.json."""

import json
from functools import cache
from pathlib import Path

from classify import Clues, StemChange, probability, song_clues, stem_clues
from compare import Comparison
from measures import Change

RULE = Path(__file__).parent / "changed_rule.json"
STEM_CLUES = ("gain", "own_tone", "eq", "fill", "unexplained")  # the largest over the stems


def difference_clues(song: Clues, stems: dict[str, Clues]) -> Clues:
    largest = {f"largest_{name}": max(abs(s[name]) for s in stems.values()) for name in STEM_CLUES} if stems else {}
    return {name: value for name, value in song.items() if not name.startswith("log_")} | largest


@cache
def _rule() -> dict[str, object]:
    return json.loads(RULE.read_text(encoding="utf-8"))


def chance_of_change(comparison: Comparison, mix: Change, stems: dict[str, StemChange]) -> float | None:
    """None without stems: the rule was only fitted and tested with them."""
    if not stems:
        return None
    each = {name: stem_clues(name, comparison, mix, stems) for name in stems}
    return probability(_rule(), difference_clues(song_clues(comparison, mix, stems), each))
