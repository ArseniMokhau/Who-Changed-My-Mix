"""Pairs with several changes, checked on generated sounds (synthetic data, tests only)."""

import random

import numpy as np

from edits import SOURCE_SR
from experiments.histories import STEMS, Workshop
from experiments.several_changes import CHAIN, ORDER, draw_types, far_apart, mixture, net_changes


def change(kind: str, stem: str | None = None) -> dict:
    return {"type": kind, "stem": stem}


def test_changes_to_a_stem_that_the_old_version_lacks_belong_to_adding_it() -> None:
    versions = [{"id": "v1", "changes": []}, {"id": "v2", "changes": [change("stem_added", "vocals")]},
                {"id": "v3", "changes": [change("stem_gain", "vocals"), change("stem_eq", "drums")]},
                {"id": "v4", "changes": [change("cut")]}]

    assert net_changes(versions, "v1", "v4") == [change("stem_added", "vocals"), change("stem_eq", "drums"), change("cut")]
    assert net_changes(versions, "v2", "v3") == [change("stem_gain", "vocals"), change("stem_eq", "drums")]


def test_neighbours_are_not_far_apart() -> None:
    pairs = far_apart()

    assert len(pairs) == 21
    assert ("v1", "v8") in pairs
    assert all(CHAIN.index(new) - CHAIN.index(old) > 1 for old, new in pairs)


def test_a_mixture_never_holds_a_cut_and_a_replaced_part() -> None:
    rng = random.Random(0)

    for _ in range(300):
        types = draw_types(rng, 5)
        assert len(set(types)) == 5
        assert not {"cut", "part_replaced"} <= set(types)
        assert types == sorted(types, key=ORDER.index)


def test_a_mixture_lists_what_was_done() -> None:
    t = np.arange(24 * SOURCE_SR) / SOURCE_SR
    stems = {s: (0.03 * np.sin(2 * np.pi * hz * t)).astype(np.float32) for s, hz in zip(STEMS, (3000, 80, 500, 900), strict=True)}
    make = Workshop(stems, stems["other"], random.Random(0), "sox")

    y, changes = mixture(make, ["stem_removed", "gain", "cut"])

    assert [c.type for c in changes] == ["stem_removed", "gain", "cut"]
    assert len(y) < 24 * SOURCE_SR
    # two changes on the same stem would hide each other, so such a draw is thrown away
    drawn = [mixture(make, ["stem_gain", "stem_eq"]) for _ in range(40)]
    assert None in drawn
    assert all(m[1][0].stem != m[1][1].stem for m in drawn if m)
