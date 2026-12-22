import pytest

from cases.hotel_edge.impulse import project


def test_unchanged_free_motion_and_first_shelf():
    base = project([])
    assert base.support is None and base.free == base.once == base.final
    assert base.blocked147 is False and base.blocked154 is None
    hit = project(range(130,135))
    assert hit.support == 140 and hit.blocked147 is None and hit.blocked154 is None
    assert hit.free != hit.once == hit.final
    with pytest.raises(ValueError):
        project([130,130])
    with pytest.raises(ValueError):
        project([129])


def test_grounded_direction_is_not_a_free_flight_release():
    # Toggle only the direction read on a supported, crouching update.
    prefix = [131,132,133,134,136]
    a,b = project(prefix), project(prefix+[140])
    assert a.support == b.support == 140
    assert a.free.speed != b.free.speed
    assert a.final == b.final and a.final is not None
