from itertools import product

import pytest

from ctcl.regions import Box, Branch, Region
from cases.summit_parent.link import Link
from cases.summit_parent.regions import Passage, Timing, region, timings


def test_union_preserves_holes_and_witnesses():
    target = Box(0, 1, 0, 1)
    r = Region(Branch(i, x, y, target) for i, (x, y) in enumerate(
        ((0, 0), (0, 0), (0, -1), (0, -3), (-1, -2))))
    assert r.vertical(0) == ((0, 2), (3, 4))
    assert r.vertical(1) == ((2, 3),)
    assert r.matches(.5, 2.5) == ()
    assert r.matches(.5, .5) == (0, 1)
    assert len(r.nearest(.5, 2.5)) == 3
    assert r.branches[-1].reachable(Box(.5, 2, 2.5, 3.5)) == Box(0, 1, .5, 1)
    assert r.branches[-1].reachable(target) is None
    assert Box(.1, .9, 1, 2).nearest_integer_shift(0, 0) is None
    with pytest.raises(ValueError):
        Region([r.branches[0]]*2)
    with pytest.raises(ValueError):
        Box(0, 1, 1, 1)


def test_pullback_lattice_and_joint_slices():
    r = Region(Branch(j, j/4, j/2, Box(1, 2.5, 3, 5)) for j in range(-2, 3))
    for x, y in product((-.5, 0, 1.25, 2.5, 3), repeat=2):
        expected = {(b.choice, (a, c)) for a, c in product(range(-8, 9), repeat=2)
                    for b in r.branches if b.target.contains(x+a+b.dx, y+c+b.dy)}
        costs = {e: abs(e[1][0])+abs(e[1][1]) for e in expected}
        assert set(r.nearest(x, y)) == {e for e in expected if costs[e] == min(costs.values())}
        assert bool(r.matches(x, y)) == any(lo <= y < hi for lo, hi in r.vertical(x))


def test_extract_edges_and_reject_ambiguous_columns():
    assert Passage.from_tiles((8, 0, 8, 32), ["#..", "#..", "...", "..#"]) == Passage(8, 0, 32, 16, 24)
    for bad in (["#..", "...", "#..", "..#"], ["..."]*4, ["#.", "..", "..", ".."]):
        with pytest.raises(ValueError):
            Passage.from_tiles((8, 0, 8, 32), bad)


def test_clock_translation_and_cost_of_not_holding_forward():
    p = Passage(328, 64, 96, 80, 88)
    assert p.target() == Box(324.5, 328.5, 90.5, 93.5)
    assert not region(p, 32, correction=2).branches
    r = region(p, 32)
    assert len(r.branches) == 54 and not r.matches(192+2/3, 150.4165)
    assert r.vertical(192+2/3)[-1][1] == pytest.approx(146.9485, abs=.0001)
    assert len(r.matches(192+2/3, 144.8013)) == 3
    assert not region(p, 32, single=True).matches(192+2/3, 150.4165)
    for timing in timings(32):
        dx, dy = timing.displacement()
        old = Link(timing.ordinary, timing.jump)
        assert dx == pytest.approx(old.projected_x(0))
        assert dy == pytest.approx(93.5-old.max_y())
        for j in (1, timing.ordinary):
            if j == timing.jump:
                continue
            actual, height = Timing(timing.ordinary, timing.jump, timing.flat, j).displacement()
            assert dx-actual == pytest.approx(6.5*(timing.ordinary-j+11)/60)
            assert dy == height
    with pytest.raises(ValueError):
        Timing(12, 1, 4, 1)
    with pytest.raises(ValueError):
        Timing(12, 1, 4).displacement(120)
