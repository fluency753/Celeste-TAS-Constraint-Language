from pathlib import Path

import pytest

from cases.summit_parent import GATE_FIRST, GATE_SUPPORT, ROUTE
from cases.summit_parent.__main__ import document
from cases.summit_parent.hold import drop, shorter
from cases.summit_parent.link import Link, approaches, links
from cases.summit_parent.plan import candidates, longest, shifts
from ctcl.ordering import Focus, Proposal, rotate, schedule


def test_rotate_preserves_orders_and_exhaustion():
    assert list(rotate([(), iter((1, 2, 3)), (4, 5), (), (6,)])) == [1, 4, 6, 2, 5, 3]
    assert list(schedule([])) == []


def test_priority_interleaves_without_deleting_candidates():
    items = [Proposal(j, at, "test", (str(at),)) for j in range(3) for at in range(1, 4)]
    items.append(Proposal(0, 99, "duplicate", ("1",)))
    plain = list(schedule(items))
    assert [p.visit for p in plain] == [0, 1, 2]*3
    rules = [Focus(2, 2, 3), Focus(2, 3, 3), Focus(1, 2, 2)]
    result = list(schedule(items, iter(rules)))
    assert len(result) == len(plain) == 9 and set(result) == set(plain)
    assert [(p.visit, p.at) for p in result[:6]] == [(2, 2), (0, 1), (1, 2), (1, 1), (2, 3), (2, 1)]
    with pytest.raises(ValueError):
        Focus(1, 2, 1)
    with pytest.raises(ValueError):
        Proposal(0, 0, "bad", ("X",))


def test_edit_domain_is_shared():
    keys = ("R", "R", "J", "J", "RX", "RX")
    rooms = [keys, keys[::-1], ("R",)*3]
    assert longest(rooms)[0] == Focus(2, 1, 3)
    assert set(schedule(candidates(rooms))) == set(schedule(candidates(rooms), longest(rooms)))
    assert all(len(p) == len(keys) for _, _, p in shifts(keys))


def test_d0_static_and_clocks():
    assert sum(len(v.beats) for v in ROUTE.visits) == 34
    assert sum(v.inputs for v in ROUTE.visits) == 1095
    assert (Path(__file__).parents[1]/"cases/summit_parent/route.md").read_text(encoding="utf-8") == document()
    assert all(b.purpose in document(True) for v in ROUTE.visits for b in v.beats)
    assert list(GATE_FIRST.starts_for(181)) == [136]
    assert list(GATE_SUPPORT.starts_for(209)) == [135]


def test_revealed_link_is_conditional():
    pool = list(links())
    assert len(pool) == 54
    assert len([l for l in pool if l.projected_x() >= 324.5]) == 11
    assert not any(l.accepts(150.4165) for l in pool)
    assert [(l.jump, l.steps) for l in pool if l.accepts(144.8013)] == [(1, 13), (1, 14), (2, 13)]
    assert [l for l in pool if l.accepts(146.5513)] == [Link(14, 1)]
    assert len({p for _, p in approaches()}) == 63
    with pytest.raises(ValueError):
        Link(11, 0)


def test_early_release_and_reconstruction():
    link = Link(14, 1)
    head = ("R",)*56
    suffix = ("J", "R")
    full = link.apply(head, suffix)
    assert len(full) == 109+len(suffix)
    assert drop(link, 10) == pytest.approx(1.75, abs=.0001)
    assert shorter(link, head, suffix, 14) == full
    assert shorter(link, head, suffix, 10)[70:74] == ("R",)*4
    with pytest.raises(ValueError):
        drop(link, 0)
    with pytest.raises(ValueError):
        drop(link, 15)
