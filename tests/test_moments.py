from collections import Counter
from fractions import Fraction as F
from importlib import import_module
from itertools import product

import pytest
import z3

from cases.corner_2a.__main__ import branches
from ctcl.moments import Band, Flight, Linear, Window, correct_right

City = import_module("cases.1a_room2_release.route").City


def test_direct_step_reference_with_a_fixed_jump():
    f = Flight(31, 285, 8, (0, 2, 4, 6, 7), ((3, F(95, 3)),))
    for bits in product((0, 1), repeat=5):
        x, v = 31, 285
        releases = dict(zip(f.free, bits))
        for i in range(8):
            if i == 3:
                v += F(95, 3)
            else:
                v -= F(65, 6) if releases.get(i) else F(13, 3)
            x += v / 60
        k = sum(bits)
        w = sum(b * n for b, n in zip(bits, f.weights))
        assert f.position.at(k, w) == x and f.speed.at(k, w) == v


@pytest.mark.parametrize("weights", [(), (5, 3, 1), (7, 6, 5, 2, 1), (3, 3, 1)])
def test_counts_inverse_and_nearest(weights):
    guard = Band("联合门槛", Linear(0, 3, -1), -2, 3)
    q = Window(weights, (guard,))
    old = (1,)*len(weights)
    expected = {}
    for bits in product((0, 1), repeat=len(weights)):
        k, w = sum(bits), sum(b * n for b, n in zip(bits, weights))
        if -2 <= 3*k-w < 3:
            expected[bits] = k, w
    assert q.groups() == Counter(expected.values())
    assert Counter(q.patterns()) == Counter(expected.keys())
    assert q.nearest(old, lambda k, w: w) == min(expected, key=lambda b: (len(b)-sum(b), expected[b][1], b))
    assert q.check().status == "sat"


def test_hole_between_attainable_weights_and_empty_answer():
    q = Window((6, 4, 2), (Band("只松一次", Linear(0, 1), 1, 2), Band("权重三", Linear(0, 0, 1), 3, 4)))
    assert not q.groups() and not list(q.patterns()) and q.nearest((0, 0, 0), None) is None
    # 权重三本身已不可达；不能归因于松键次数。
    assert q.check().conflict == ("权重三",)


def test_high_speed_precondition_and_restricted_domain():
    with pytest.raises(ValueError, match="高速段"):
        Flight(0, 140, 8, tuple(range(8)))
    f = Flight(0, 140, 8, tuple(range(8)), release_limit=1)
    assert sum(f.window().groups().values()) == 9
    assert f.window().check(Band("多松", Linear(0, 1), low=2)).status == "unsat"
    with pytest.raises(ValueError):
        Flight(0, 300, 8, (2,), ((2, 0),))
    with pytest.raises(ValueError):
        Flight(0, 300, 8, (8,))
    with pytest.raises(ValueError):
        Band("不要隐式浮点", Linear(1), 0.5)
    with pytest.raises(ValueError):
        f.window(Band("重复", f.position, 1), Band("重复", f.speed, 2))


def test_1a_targets_and_conflicts_are_derived():
    city = City()
    q = city.window(False, False)
    assert len(list(q.patterns())) == 15
    assert {k for k, w in q.groups()} == {2}
    assert q.check(Band("一次", Linear(0, 1), 1, 2)).conflict == ("第二墙未早撞", "一次")
    assert q.check(Band("三次", Linear(0, 1), 3, 4)).conflict == ("第一墙够到", "三次")
    assert city.window(True, False).check(Band("三次", Linear(0, 1), 3, 4)).status == "sat"
    assert len(list(city.window(True, False).patterns())) == 784
    wide = list(city.window(True, True).patterns())
    assert Counter(sum(b[:6]) for b in wide) == {0: 21, 1: 42, 2: 15}
    assert not City(ledge=257).window(True, True).groups()
    assert len(list(City(ledge=254).window(True, True).patterns())) > len(wide)
    assert City(wall2=161).window(False, False).groups() != q.groups()


def test_1a_witness_preserves_other_buttons():
    old = ("",)*16 + ("R",)*6 + ("RDJ",)*8
    p = City().witness(old, (1,)*13, True)
    assert p == ("",)*22 + ("RDJ",) + ("DJ",)*7
    with pytest.raises(ValueError):
        City().witness(p, (0,)*6)
    with pytest.raises(ValueError):
        City().witness(old, (0,)*7)


@pytest.mark.parametrize("checks", [(z3.unknown,), (z3.unsat, z3.unknown)])
def test_unknown_never_becomes_a_conflict(monkeypatch, checks):
    answers = iter(checks)
    monkeypatch.setattr(z3.Solver, "check", lambda *args: next(answers))
    monkeypatch.setattr(z3.Solver, "reason_unknown", lambda self: "timeout")
    result = City().window().check()
    assert result.status == "unknown" and result.reason == "timeout" and not result.conflict


def test_correction_is_discrete_and_bounded():
    cases = dict(correct_right(Linear(0, 1), clear=5, max_pixels=3))
    assert [p for p, guard in cases.items() if guard.accepts(4, 0)] == [1]
    assert [p for p, guard in cases.items() if guard.accepts(7, 0)] == [0]
    assert not any(g.accepts(1, 0) for g in cases.values())
    with pytest.raises(ValueError):
        list(correct_right(Linear(0), clear=5, max_pixels=-1))


def test_contact_motion_changes_the_exit_bucket():
    fixed = {bits: n for n, q in branches() for bits in q.patterns()}
    wide = {bits: n for n, q in branches(True) for bits in q.patterns()}
    assert Counter(fixed.values()) == {0: 2, 1: 1}
    assert Counter(wide.values()) == {0: 2, 1: 7}
    assert {b[:-1]: n for b, n in wide.items() if b[-1]} == fixed
    assert fixed[(1, 0, 1, 0, 0, 0, 0, 0)] == 1
    for n, query in branches(True):
        assert (query.check().status == "sat") == bool(query.groups())


def test_same_speed_displacement_resolution_and_large_count():
    flight = Flight(0, 200, 8, tuple(range(8)))
    dx = flight.displacement_change((0,)*7 + (1,))
    assert dx.at(1, 1) == 0 and dx.at(1, 4) == -F(13, 40)
    assert sum(Window(tuple(range(30, 0, -1)), ()).groups().values()) == 2**30
