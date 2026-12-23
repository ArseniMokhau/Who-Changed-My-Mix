"""The test sets, checked on generated sound."""

import numpy as np

from experiments.build_testsets import conditions, in_room
from model import EDITS


def test_rooms_are_not_an_edit() -> None:
    rooms = [steps for test_set, _, steps in conditions() if test_set == "rooms"]

    assert any(not {s.kind for s in steps} & set(EDITS) for steps in rooms)
    assert all(s.kind != "room" for steps in rooms for s in steps[1:])  # the room comes first, as in a live recording


def test_a_room_keeps_length_and_loudness() -> None:
    y = np.random.default_rng(0).normal(0, 0.1, 44100).astype(np.float32)
    echo = np.zeros(20000, dtype=np.float32)
    echo[[0, 9000]] = 1.0, 0.5

    out = in_room(y, echo)

    assert out.shape == y.shape
    assert np.isclose(out.std(), y.std(), rtol=0.01)
    assert np.corrcoef(out[9000:], y[:-9000])[0, 1] > 0.3
