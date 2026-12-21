from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path

import pytest

from cases.city_chain import ROUTE, approach, finish, top_y
from cases.city_chain.__main__ import document
from cases.city_chain.edits import Carry, Rise, carries, rises
from cases.city_chain.recovery import release
from ctcl.intent import Beat, Lag, Route, Visit


def test_visit_spans_and_versions():
    snapshot = Path(__file__).parents[1] / "cases/city_chain/route.md"
    assert snapshot.read_text(encoding="utf-8") == document()
    assert sum(v.inputs for v in ROUTE.visits) == 303
    assert sum(len(v.beats) for v in ROUTE.visits) == 29
    for a, b in zip(ROUTE.visits, ROUTE.visits[1:]):
        assert a.start+a.ticks+40 == b.start
    for v in ROUTE.visits:
        for b in v.beats:
            for text in (ROUTE.markdown(), ROUTE.markdown(prose=True)):
                assert b.observation in text and b.purpose in text
    assert "二块" in ROUTE.upstream("双借")
    assert ROUTE.affected("双借") == ("恢复", "冲线")
    assert "先回看：被推\n先复核：恢复" in ROUTE.focus("双借")
    for lookup in (ROUTE.affected, ROUTE.upstream):
        with pytest.raises(KeyError):
            lookup("unknown")


def test_branch_and_freeze():
    a = Beat("a", 1, 1, "hit", "jump")
    b = Beat("b", 3, 1, "freeze", "wait")
    c = Beat("c", 4, 2, "wall", "rise", ("a",))
    room = Visit("a", 0, 4, 2, (a, b, c))
    route = Route("r", (room,))
    assert route.upstream("c") == ("a",)
    assert route.affected("a") == ("c",)
    for bad in (replace(room, inputs=5), replace(room, ticks=4),
                replace(room, beats=(b, c)), replace(room, beats=(a, a, c)),
                replace(room, beats=(a, replace(b, tick=4), c)),
                replace(room, beats=(a, replace(b, tick=0), c)),
                replace(room, beats=(replace(a, needs=("b",)), b, c))):
        with pytest.raises(ValueError):
            Route("r", (bad,))
    with pytest.raises(ValueError):
        Route("r", (room, replace(room, start=1)))


def test_lag_has_no_default_event():
    lag = Lag("platform", "jump", 2, 3)
    assert lag.check({"jump": 7}) is None
    assert lag.check({"jump": None, "platform": 5}) is None
    assert list(lag.starts_for(7)) == [4, 5]
    for i in range(9):
        assert lag.check({"platform": i, "jump": 7}) == (i in lag.starts_for(7))
    with pytest.raises(ValueError):
        lag.check({"platform": 0, "jump": 3.5})
    with pytest.raises(ValueError):
        Lag("a", "b", 2, 1)


def test_development_queries():
    first, both = approach()
    assert len(set(first.patterns())) == 85
    assert set(both.patterns()) == set(first.patterns())
    assert sum(approach(edge=3019)[1].groups().values()) < 85
    assert list(finish().patterns()) == [(0,)*9]
    assert top_y(71) == F("-1800.15")-20-F(290*16-15, 60)
    assert top_y(70) > F("-1898.5")
    with pytest.raises(ValueError):
        top_y(69)


def test_clearance_is_not_release_speed():
    assert release(F("-2041.55"), 1)[0] is None
    assert release(F("-2041.55"), 2)[0] == 4
    assert release(F("-2042.3251"), 1)[0] == 4
    assert release(F("-2042.3251"), 1, boost=0)[0] is None
    assert release(F("-2047.4918"), 1)[0] == 2
    assert release(F("-2047.7418"), 1)[0] == 1
    with pytest.raises(ValueError):
        release(-2047.5, 1)
    with pytest.raises(ValueError):
        release(-2047, 0)


def test_edit_domains_with_synthetic_prefixes():
    up = ("",)*33 + ("R",)*2 + ("RJ",) + ("R",)*4 + ("RDX",)*15 + ("L",)*2
    up += ("LJ",)*2 + ("",)*8 + ("UG",)*7 + ("UV",)*8 + ("J",)*17
    side = ("",)*43 + ("LJG",)*18 + ("",)*5 + ("G",) + ("UZ",)*13
    side += ("RJ", "R", "R", "RKG") + ("R",)*13
    assert Rise(36, 41, 10, 7, 8).apply(up) == up
    assert len({edit.apply(up) for edit in rises()}) == 405
    assert Carry(61, 13, 1, 1).apply(side) == side
    assert len({edit.apply(side) for edit in carries()}) == 720
    assert Carry(61, 14, 3, 1).apply(side)[81:85] == ("RJ",)*3 + ("RKG",)
    with pytest.raises(ValueError):
        Carry(61, 14, 4, 1).apply(side)
    with pytest.raises(ValueError):
        Rise(36, 41, 10, 7, 8).apply(up[:-1])
    with pytest.raises(ValueError):
        Carry(61, 13, 1, 1).apply(side[:45]+("J",)+side[46:])
