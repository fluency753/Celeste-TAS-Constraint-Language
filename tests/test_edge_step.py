import pytest

from ctcl.crossing import Platform
from ctcl.edge_step import at_top
from ctcl.rejoin import Horizontal


TOP = Platform("ledge", 0, 16, 20)


def test_approaching_from_outside_and_leaving_from_inside():
    outside = Horizontal(20, 0, -100)
    landing = at_top(TOP, outside, 20, -1, True)
    assert not landing.supported and not landing.duck and landing.overlaps_after
    assert landing.horizontal == outside.coast([-1])
    leaving = at_top(TOP, Horizontal(19, 0, 120), 20, 1, True)
    assert leaving.supported and leaving.duck and not leaving.overlaps_after


def test_changed_direction_only_matters_when_not_ducking():
    v = Horizontal(14, .22, -120)
    assert at_top(TOP, v, 20, -1, True) == at_top(TOP, v, 20, 0, True)
    assert at_top(TOP, v, 20, -1, True).horizontal.speed == pytest.approx(-111.66665)
    assert at_top(TOP, v, 20, -1, False).horizontal.speed == pytest.approx(-113.33332)
    assert at_top(TOP, v, 20, 0, False).horizontal.speed == pytest.approx(-103.33330)
    with pytest.raises(ValueError):
        at_top(TOP, v, 19, 0, True)
