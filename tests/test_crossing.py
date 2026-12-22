import pytest

from ctcl.crossing import Platform, crossings


def test_integer_overlap_differs_at_a_shared_half_pixel():
    ledge = Platform("a", 10, 30, 15)
    assert [ledge.overlaps(x) for x in (6,7,33,34)] == [False,True,True,False]
    assert ledge.clearances(33.5)[1] == 0
    with pytest.raises(ValueError):
        ledge.overlaps(33.5)
    with pytest.raises(ValueError):
        Platform("a", 30, 30, 10)


def test_crossing_uses_previous_integer_foot_and_keeps_the_edge():
    ledge = Platform("a", 10, 30, 15)
    rows = [(35,.1,12,False), (34,.2,15,False), (34,-.3,18,False)]
    one, = crossings([ledge], rows)
    assert one.step == 2 and one.right_margin == pytest.approx(.2)
    assert not crossings([ledge], rows[::-1])
    assert not crossings([ledge], rows[:2]+[(34,-.3,18,True)])
    assert not crossings([ledge], rows, radius=2)
    assert len(crossings([ledge, Platform("b", 32, 42, 15)], rows)) == 2
    with pytest.raises(ValueError):
        crossings([ledge], rows[0:1])
