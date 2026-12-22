import pytest

from ctcl.surfaces import descent_checks, exposed_tops


def test_tops_split_around_covered_tile_and_keep_last_column():
    tops = list(exposed_tops(["..#..", ".####", ".####"], 16, -32))
    assert [(p.left,p.right,p.top) for p in tops] == [(32,40,-32),(24,32,-24),(40,56,-24)]
    with pytest.raises(ValueError):
        list(exposed_tops(["..", "."],0,0))
    with pytest.raises(ValueError):
        list(exposed_tops([".?"],0,0))


def test_stepping_off_has_two_observations_and_distinct_edges():
    platform, = exposed_tops(["##"], 80, 24)
    samples = [None, (79,.1,24,False), (76,.4,27,True), (72,.1,25,False)]
    result = descent_checks(samples, [("solid",platform)])
    assert result["missing"] == [2]
    row, = result["boundaries"]
    assert row["input"] == 3 and row["ground"] and row["before_at_top"] and row["before_overlap"]
    assert not row["after_overlap"] and row["left_margin"] == pytest.approx(.1)
    assert row["clear_left"] == 76 and row["clear_right"] == 100
