from copy import deepcopy
from fractions import Fraction
import random

import pytest

from ctcl.worksheet import query


def check(name, terms, low, high):
    return dict(name=name, terms=terms, band=[low, high], source="test hypothesis", back="first contact")


def test_do_not_mix_marginal_witnesses():
    sheet = dict(rows={"fast":{"x":7,"y":2}, "high":{"x":5,"y":4}},
                 checks=[check("reach", {"x":1}, 6, None), check("rise", {"y":1}, 3, None)])
    out = query(sheet)
    assert out["counts"]["match"] == 0
    assert [r["issues"][0]["name"] for r in out["rows"]] == ["rise","reach"]
    assert query(dict(sheet, omit=["reach"]))["rows"][1]["status"] == "match"


def test_disjoint_negative_coefficient_and_strict_upper():
    sheet = dict(values={"at":40}, rows={"a":{"extra":0},"b":{"extra":5},"c":{}},
                 checks=[check("age", {"at":1,"extra":1,"start":-1}, 12, 15)],
                 solve=dict(field="start", range=[20, 40]))
    result = query(sheet)
    assert result["counts"]["unknown"] == 3
    assert result["inverse"] == dict(field="start", status="partial", windows=[[26,28],[31,33]], unknown_rows=["c"])
    assert query(dict(sheet, change={"start":29}))["counts"]["outside"] == 2


def test_dependencies_invalidate_measurements_not_independent_resets():
    sheet = dict(values=dict(trigger=20, speed=3, travel=5, stock=2),
                 depends=dict(speed=["trigger"], travel=["speed"]),
                 checks=[check("use",{"travel":1},4,None),check("supply",{"stock":1},1,None)],
                 solve=dict(field="trigger",range=[10,22]))
    original = deepcopy(sheet)
    result = query(dict(sheet, change={"trigger":19}))
    assert result["stale"] == ["speed","travel"]
    assert result["rows"][0]["issues"] == [{"name":"use","status":"unknown","missing":["travel"]}]
    assert query(sheet)["inverse"]["status"] == "partial"
    assert query(dict(sheet, change={"trigger":19,"travel":6}))["counts"]["match"] == 1
    bad = query(dict(sheet, change={"trigger":19,"stock":0}))["rows"][0]
    assert bad["issues"][0]["status"] == "unknown" and bad["status"] == "outside"
    assert bad["inverse"]["status"] == "empty"
    assert sheet == original


def test_omitting_a_check_makes_its_measurements_stale():
    sheet = dict(values=dict(x=5, dash=1, travel=9),
                 depends=dict(travel=["dash"]),
                 checks=[dict(check("land",{"x":1},4,7),provides=["dash"]),
                         check("corner",{"travel":1},8,None)])
    assert query(sheet)["counts"]["match"] == 1
    out = query(dict(sheet, omit=["land"]))
    assert out["stale"] == ["dash","travel"] and out["unlinked"] == []
    assert out["rows"][0]["issues"] == [{"name":"corner","status":"unknown","missing":["travel"]}]
    # Another action supplies the same thing and its effect was measured again.
    again = query(dict(sheet, omit=["land"], change={"dash":1,"travel":10}))
    assert again["counts"]["match"] == 1 and again["stale"] == []
    assert query(dict(sheet, omit=["land"], change={"dash":1}))["stale"] == ["travel"]
    silent = dict(sheet, checks=[check("land",{"x":1},4,7), sheet["checks"][1]], omit=["land"])
    assert query(silent)["counts"]["match"] == 1 and query(silent)["unlinked"] == ["land"]
    with pytest.raises(ValueError):
        query(dict(sheet, checks=[dict(check("land",{"x":1},4,7),provides=["dahs"])]))


def test_inverse_against_direct_small_domain():
    rng = random.Random(20261222)
    for _ in range(300):
        terms = []
        for i in range(3):
            a = rng.choice([-3, -1, 1, 2, 4])
            b = rng.choice([-5, -1, 2, 4])
            lo = rng.randrange(-11, 7)
            hi = lo + rng.randrange(1, 22)
            terms.append((a,b,lo,hi))
        rules = [check(str(i), {"x":str(Fraction(a,3)), "y":b}, lo, hi)
                 for i,(a,b,lo,hi) in enumerate(terms)]
        y = rng.randrange(-4, 5)
        result = query(dict(values={"y":y}, checks=rules, solve=dict(field="x",range=[-20,20])))
        want = [x for x in range(-20,21) if all(3*lo <= a*x+3*b*y < 3*hi for a,b,lo,hi in terms)]
        assert result["inverse"]["windows"] == ([[min(want),max(want)]] if want else [])


@pytest.mark.parametrize("bad", [
    {"rows":{}}, {"checks":[]}, {"omit":["absent"]}, {"change":{"typo":1}},
    {"values":{"x":float("nan")}}, {"rows":{"a":{"x":2}}}, {"solve":{"field":"x","range":[0,1.5]}},
    {"checks":[check("x",{"x":0},0,1)]}, {"checks":[check("x",{"x":1},0,1)]*2},
])
def test_bad_input_is_not_an_empty_solution(bad):
    with pytest.raises(ValueError):
        query(dict({"values":{"x":1},"checks":[check("bound",{"x":1},0,1)]}, **bad))
