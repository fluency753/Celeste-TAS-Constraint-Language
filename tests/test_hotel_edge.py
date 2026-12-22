from itertools import product

import pytest

from cases.hotel_edge import HOTEL
from cases.hotel_edge.__main__ import drop_query


def test_falling_to_the_boundary_is_not_an_exit():
    assert drop_query(14)[0] == -132
    assert drop_query(14)[3] == [[1, 8]]
    assert drop_query(15)[3] == [[-3, 8]]
    with pytest.raises(ValueError):
        drop_query(16)


def test_horizontal_choices_and_next_room_projection():
    options = list(HOTEL.passing())
    assert len(options) == 19
    assert [i for i in range(12) if all(path[i]==0 for path,_ in options)] == list(range(5))
    arrivals = [HOTEL.transfer(x, tail) for _,x in options for tail in product((-1,0,1),repeat=3)]
    assert len(set(arrivals)) == 19
    assert sum(HOTEL.wall_step(x)==8 for x in arrivals) == 91
    with pytest.raises(ValueError):
        HOTEL.transfer(options[0][1], [0])


def test_shortest_return_to_rest_includes_a_neutral_update():
    from cases.hotel_edge.cancel import neutralize

    assert neutralize(2) is None
    pattern, trace = neutralize()
    assert pattern == (1, 0, -1, 0)
    assert trace[0] == trace[-1] and trace[2].speed == 0 and trace[2].counter > .18
    assert all(p.pixel == 0 for p in trace)
