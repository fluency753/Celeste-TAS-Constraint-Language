from fractions import Fraction
from itertools import product
from math import comb

import pytest

from ctcl.milestones import groups, query
from ctcl.moments import Flight


def test_against_all_paths_and_signed_fractional_boundaries():
    original = [1,0,1,1,0,0,1,0]
    reads = [dict(name="first", step=3, x="5/2", side="left", clear=2),
             dict(name="second", step=4, x=3.6, side="right", clear=4),
             dict(name="third", step=4, x=3.6, side="left", clear=3)]
    for sign in (-1,1):
        expected = {}
        for bits in product((0,1), repeat=8):
            if sum(bits) > 5:
                continue
            verdicts = []
            loss = Fraction(0)
            area = [0]
            for bit, old in zip(bits,original):
                loss += (bit-old)*Fraction(13,2)
                area.append(area[-1]+loss/60)
            for r in reads:
                x = Fraction(str(r["x"]))-sign*area[r["step"]]
                d = (x-r["clear"])*(1 if r["side"]=="right" else -1)+Fraction(1,2)
                verdicts.append(None if d==0 else d>0)
            key = sum(bits),sum(b*(8-i) for i,b in enumerate(bits)),tuple(verdicts)
            mask = int("".join(map(str,bits)),2)
            n,first = expected.get(key,(0,mask))
            expected[key] = n+1,first
        assert groups(original,sign*220,5,reads)==expected
        assert any(None in key[2] for key in expected)


def test_total_and_unobserved_groups_match_existing_window():
    found = groups([0]*30, 300, 11, [])
    oracle = Flight(0,300,30,tuple(range(30)),release_limit=11).window()
    assert {(k,w):v[0] for (k,w,_),v in found.items()}==oracle.groups()
    assert sum(v[0] for v in found.values())==sum(comb(30,k) for k in range(12))


def test_endpoint_splits_when_a_reader_occurs_midflight():
    r = dict(name="before", step=1, x=9.6, side="right", clear=10)
    result = query(dict(original=[0]*4, vx=200, limit=2, reads=[r]))
    assert result["split"]==1 and result["with_ties"]==0
    pair, = result["examples"]
    assert (pair["k"],pair["w"])==(2,5)
    assert pair["branches"]==[dict(count=1,release=[2,3],verdicts=[True]),
                              dict(count=1,release=[1,4],verdicts=[False])]
    for bad in ([dict(r,step=0)], [r,r], [dict(r,side="center")], [dict(r,x="NaN")]):
        with pytest.raises(ValueError):
            groups([0]*4, 200, 2, bad)
    with pytest.raises(ValueError):
        groups([0]*4, 100, 2, [r])
