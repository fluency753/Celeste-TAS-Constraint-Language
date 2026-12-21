from fractions import Fraction as F

import pytest

from ctcl.moments import Flight
from ctcl.pulse import Vertical, aim, pulses


def test_project_height_and_keep_same_projection_alternatives():
    f = Flight(0, 200, 3, (0, 1, 2))
    choices = list(pulses(5, ("RJ", "J", "LJ"), 2))
    assert len(choices) == 28
    hits = aim(f, Vertical(0, 0, 0), ("LD",)*5, choices, target_y=1, target_x=10)
    assert hits
    assert hits[0].key == "RJ"
    assert {(p.offset, p.width) for p in hits if p.key == "J"} == {
        (p.offset, p.width) for p in hits if p.key == "LJ"}
    assert all(len(p.apply(("LD",)*5)) == 5 for p in hits)


def test_replay_projection_3a():
    f = Flight(F("6140.200042486191"), F("217.16635131835938"), 9, tuple(range(9)))
    y = Vertical(-255, -.24998808, .0002117157)
    hits = aim(f, y, ("LD",)*29, pulses(29, ("RJ", "J", "LJ", "R")),
               target_y=-246, target_x=F("6167.547245144844"))
    assert len(hits) == 12
    assert (hits[3].offset, hits[3].width, hits[3].key) == (2, 2, "RJ")


def test_invalid_vertical_and_controls():
    with pytest.raises(ValueError):
        Vertical(0, 0, 150).step(False)
    with pytest.raises(ValueError):
        Vertical(0, .51, 0)
    with pytest.raises(ValueError):
        aim(Flight(0, 200, 1, (0,)), Vertical(0, 0, 0), ("X",), pulses(1, (), 1),
            target_y=0, target_x=1)
