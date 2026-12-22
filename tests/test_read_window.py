from itertools import product

import pytest

from cases.ledge_chain import reads, vertical
from ctcl.read_window import Window, query


def test_same_horizontal_value_can_be_limited_by_two_different_actions():
    gates = reads()
    w = Window(gates)
    x = w.bounds["x"]
    assert x["lower"]==["corner"] and x["upper"]==["land"]
    assert x["low"]==pytest.approx(1014.2785)
    assert w.check(1015,-1)["status"]=="inside"
    assert w.check(1014,-1)["outside"]==["corner"]
    assert w.check(1015,-.5)["outside"]==["above"]
    assert w.check(1015,None)["unknown"]==["above","cross"]
    assert w.check(x["low"],-1)["unknown"]==["corner"]
    assert Window(gates,omit=["corner"]).check(1014,-1)["status"]=="inside"
    stale = Window(gates,changed=["jump"])
    assert stale.check(1014,-1)["unknown"]==["corner"]
    assert stale.bounds["x"]["lower"]==["right"]
    assert query(dict(reads=gates,changed=["diagonal"]))["pending"].keys()=={g["name"] for g in gates}


def test_withdrawing_a_contact_also_withdraws_what_it_supplied():
    gates = reads()
    for name in ("above","right","cross","land"):
        w = Window(gates,omit=[name])
        assert w.check(1014.9,-2) == dict(status="unknown",outside=[],unknown=["corner"])
        assert w.pending["corner"]["withdrawn"] == {"jump":[name],"second_dash":[name]}
        assert w.unlinked == [] and "corner" not in w.bounds["x"]["lower"]
    # A known violation elsewhere still refutes the conjunction.
    assert Window(gates,omit=["cross"]).check(1016,-2)["status"]=="outside"
    # The last read supplies nothing here, so dropping it is a plain relaxation.
    assert Window(gates,omit=["corner"]).check(1014,-1)["status"]=="inside"


def test_silent_or_mistyped_supply_is_reported_not_assumed_harmless():
    plain = [{k:v for k,v in g.items() if k!="provides"} for g in reads()]
    q = query(dict(reads=plain,omit=["land"],points={"p":[1014.9,-2]}))
    assert q["points"]["p"]["status"]=="inside" and q["unlinked"]==["land"]
    assert query(dict(reads=plain,omit=["corner"]))["unlinked"]==[]
    typo = [dict(g,provides=["jmup"]) if g["name"]=="land" else g for g in reads()]
    assert Window(typo,omit=["land"]).unlinked==["land"]
    none = [dict(g,provides=[]) if g["name"]=="land" else g for g in reads()]
    assert Window(none,omit=["land"]).unlinked==[]
    with pytest.raises(ValueError):
        Window([dict(reads()[0],provides=["a","a"])])


def test_against_explicit_integer_checks_and_tied_extremes():
    gates = reads()
    gates.append(dict(gates[-1],name="same"))
    w = Window(gates,margin=0)
    assert w.bounds["x"]["lower"]==["corner","same"]
    for u,v in product(range(1005,1021),range(-7,5)):
        pt = {"x":u+.17,"y":v+.29}
        violated = []
        for g in gates:
            pixel = round(pt[g["axis"]]+g["shift"])
            lo,hi = g["pixels"]
            if (lo is not None and pixel<lo) or (hi is not None and pixel>hi):
                violated.append(g["name"])
        assert w.check(**pt)["outside"]==violated
    assert w.check(x=1014,y=None)["status"]=="outside"


def test_missing_one_read_does_not_fabricate_a_constraint():
    gate = dict(reads()[0],shift=None)
    result = query(dict(reads=[gate],points={"p":[0,0]}))
    assert result["pending"]=={"above":{"changed":[],"missing":True}}
    assert result["points"]["p"]["status"]=="unknown"
    assert result["bounds"]["y"]["high"] is None


@pytest.mark.parametrize("changes", [
    {"axis":"z"},{"pixels":[True,4]},{"pixels":[None,None]},{"pixels":[5,4]},
    {"source":""},{"shift":float("inf")},{"depends":["x","x"]},{"at":0},
])
def test_reject_invalid_read(changes):
    with pytest.raises(ValueError):
        Window([dict(reads()[0],**changes)])


def test_reject_ambiguous_or_impossible_instructions():
    g = reads()
    for options in ({"margin":.5},{"omit":["typo"]},{"changed":["typo"]},{"omit":[r["name"] for r in g]}):
        with pytest.raises(ValueError):
            Window(g,**options)
    for bad in ([g[0],g[0]],g[::-1],[]):
        with pytest.raises(ValueError):
            Window(bad)


def test_one_extra_update_of_fast_descent_changes_the_branch():
    start = (-72,.25043106,240,240)
    w = Window(reads())
    feet,rem,_ = vertical(*start,[False]+[True]*16)
    assert w.check(1015,feet+rem)["outside"]==["cross"]
    feet,rem,_ = vertical(*start,[True]*17)
    assert w.check(1015,feet+rem)["status"]=="inside"
