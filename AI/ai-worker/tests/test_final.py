"""The final tables, on a few made-up rows."""

import numpy as np

from experiments.final import EDITED, HELD_OUT, UNEDITED, measures, prepare

ROWS = [
    {"set": s, "condition": c, "song": song, "edits": e, "found": f, "score": x}
    for song in ("a", "b")
    for s, c, e, f, x in (
        ("originals", "original", "", "", "0.1"), ("originals", "mp3 128", "", "", "0.2"), ("mixing", "eq_bass", "", "resample", "0.6"),
        ("rooms", "reverb 0.9", "", "", "0.1"), ("rooms", "minster_near", "", "", "0.9"), ("rooms", "minster_far", "", "", "0.9"),
        ("rooms", "cathedral", "", "", "0.9"),
        *(("tools", f"time_stretch 0.8 {t}", "time_stretch", "time_stretch", "0.8") for t in ("librosa", "pedalboard", "ffmpeg", "sox")),
        ("audacity", "pitch_shift 1 audacity", "pitch_shift", "", "0.4"), ("audacity", "resample 0.8 audacity", "resample", "", "0.3"),
        ("resample", "resample 0.8 sox", "resample", "", "0.3"),
        *(("combined", f"stretch 0.8 pitch -3 {t}", "time_stretch|pitch_shift", "pitch_shift|time_stretch", "0.9") for t in ("librosa", "sox")),
        *(("rooms", f"{r} time_stretch 1.1 sox", "time_stretch", "", "0.3") for r in ("minster_near", "cathedral")),
    )
]


def test_the_primary_group_holds_sox_and_audacity_but_no_speed_changes() -> None:
    held_out = {r["condition"] for r in ROWS if EDITED[HELD_OUT](r)}

    assert held_out == {"time_stretch 0.8 sox", "pitch_shift 1 audacity"}


def test_rooms_do_not_lower_the_rank_score_and_order_of_edits_does_not_matter() -> None:
    m = measures(prepare(ROWS), np.ones(len(ROWS)))

    assert m[HELD_OUT, "flagged"] == 0.5
    assert m["tools, sox", "rank"] == 1.0  # the rooms score higher, but are not compared
    assert m["two edits, sox", "right_edits"] == 1.0
    assert m["unedited, mixing", "flagged"] == 1.0
    assert set(m) >= {(g, "flagged") for g in UNEDITED}


def test_a_method_that_only_hears_the_room_gets_no_credit_in_the_same_room() -> None:
    m = measures(prepare(ROWS), np.ones(len(ROWS)))

    assert m["edited, minster", "rank"] > 0.5
    assert m["edited, minster", "rank_same_room"] == 0
