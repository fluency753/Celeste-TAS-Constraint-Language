from itertools import product

import pytest

from cases.ledge_chain import horizontal, vertical, reads
from cases.ledge_chain.freedom import prepare, solve_axis
from ctcl.read_window import Window


@pytest.mark.parametrize("axis",["x","y"])
def test_every_marginal_and_witness_against_brute_force(axis):
    start = (1,.09,42) if axis=="x" else (0,-.11,213,220)
    alphabet = (-1,0,1) if axis=="x" else (False,True)
    def position(bits):
        if axis=="x":
            last = horizontal(*start,bits)
            return last.pixel+last.counter
        p,c,_ = vertical(*start,bits)
        return p+c
    for n in range(1,8):
        all_paths = {seq:position(seq) for seq in product(alphabet,repeat=n)}
        lo,hi = min(all_paths.values()),max(all_paths.values())
        bounds = {"low":lo+.15*(hi-lo),"high":hi}
        result = solve_axis(start,n,bounds,axis)
        slack = {k:min(v-bounds["low"],hi-v) for k,v in all_paths.items()}
        inside = [path for path,d in slack.items() if d>.001]
        assert result["count"]==len(inside)
        assert result["uncertain"]==sum(abs(d)<=.001 for d in slack.values())
        assert all(s in inside for s in result["witnesses"]+result["samples"])
        for i,choices in enumerate(result["choices"]):
            assert set(choices)=={p[i] for p in inside}=={p[i] for p in result["witnesses"]}


def test_incomplete_and_empty_are_distinct():
    x = (1004,.18055625,0)
    slow = (-68,.1671052,234.99998,234.99998)
    assert prepare(x,slow,16)["status"]=="empty"
    result = prepare(x,slow,16,limit=1)
    assert result["status"]=="incomplete" and result["count"] is None
    with pytest.raises(ValueError):
        prepare(x,(-68,0,0,160),4)


def test_all_bits_are_not_a_witness():
    x = (1004,.18055625,0)
    y = (-68,.2504387,240,240)
    result = prepare(x,y,16)
    assert result["status"]=="found"
    assert result["x"]["choices"]==[[-1,0,1]]*16
    assert result["y"]["choices"]==[[True]]*16
    assert 0<result["count"]<3**16
    w = Window(reads())
    for h,v in result["witnesses"]:
        end = horizontal(*x,h)
        p,c,_ = vertical(*y,v)
        assert w.check(end.pixel+end.counter,p+c)["status"]=="inside"
