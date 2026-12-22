from itertools import product

import pytest

from ctcl.rejoin import Chain, Horizontal, Sample, releases


def test_repeated_marks_and_freeze_are_relative_to_actual_anchor():
    old = [Sample(8, ("land",)), Sample(9, ("jump",)), Sample(9, ()), Sample(10, ("jump",))]
    branch = Chain.capture(old, 1, "land", [(2, "jump"), (4, "jump")])
    new = [Sample(1, ()), Sample(2, ("land",)), Sample(3, ("jump",)), Sample(3, ())]
    assert branch.check(new, 1).status == "unknown"
    short = branch.check(new, 2)
    assert short.status == "unknown" and short.matched == 1
    miss = branch.check(new + [Sample(4, ("grab",))], 2)
    assert miss.status == "mismatch" and miss.expected.inputs == 3 and miss.observed.events == ("grab",)
    assert branch.check(new + [Sample(5, ("jump",))], 2).status == "mismatch"
    assert branch.check(new + [Sample(4, ("other", "jump"))], 2).status == "matched"
    with pytest.raises(ValueError):
        Chain.capture(old, 1, "land", [(3, "jump")])
    with pytest.raises(ValueError):
        Chain.capture(old, 1, "land", [(4, "jump"), (2, "jump")])


@pytest.mark.parametrize("direction", (-1, 1))
def test_projection_keeps_every_mask_and_inverts_only_integer_shifts(direction):
    start = Horizontal(30, .49, direction*98)
    target = Horizontal(30+4*direction, 0, 0)
    options = releases(start, 5, target, 3, direction)
    assert len(options) == 13
    assert options[0].rank(target) == min(o.rank(target) for o in options)
    masks = set()
    for o in options:
        m = tuple(direction if k else 0 for k in o.edit.apply(("F",)*5))
        masks.add(m)
        assert o.end == start.coast(m)
        low, high = o.end.entry_offsets(28, 32)
        for dx in range(low-1, high+2):
            x = Horizontal(30+dx, .49, direction*98).coast(m).pixel
            assert (28 <= x <= 32) == (low <= dx <= high)
    def contiguous(m):
        zeros = [i for i, move in enumerate(m) if not move]
        return not zeros or zeros[-1]-zeros[0]+1 == len(zeros) <= 3
    assert masks == {m for m in product((direction, 0), repeat=5) if contiguous(m)}


def test_launch_is_observed_not_an_air_step():
    a, b = Horizontal(5, 0, 120), Horizontal(4, 0, 80)
    rows = releases(None, 2, b, 2, launch=(a, b))
    assert {(o.edit.offset, o.edit.width): o.end for o in rows} == {
        (0, 0): a.coast([1]), (1, 1): a.coast([0]), (0, 1): b.coast([1]), (0, 2): b.coast([0])}
    with pytest.raises(ValueError):
        releases(a, 2, b, launch=(a, b))
    with pytest.raises(ValueError):
        releases(None, 2, b)
    with pytest.raises(ValueError):
        a.entry_offsets(2, 1)


def test_city_rejoin_can_change_an_intermediate_time_and_still_deliver():
    from cases.city_rejoin import BEFORE_B, OLD, USE, example, windows

    trace = [Sample(0, ("回冲",))] + [Sample(1, ()) for _ in range(72)]
    for mark in USE.needs:
        for i in range(mark.inputs, len(trace)):
            trace[i] = Sample(mark.ticks, (mark.event,) if i == mark.inputs else ())
    trace[42] = Sample(39, ("保速恢复",))
    assert OLD.check(trace, 1).expected.event == "保速恢复"
    assert BEFORE_B.check(trace, 1).status == USE.check(trace, 1).status == "matched"
    trace[60] = Sample(57, ("上冲试按",))
    assert USE.check(trace, 1).expected.event == "有冲并上冲"
    assert windows(50) == ((64, 86), (96, 109))
    one, unknown = example(1)
    assert unknown is None and {i for i, end in one if end.pixel == 242} == set(range(70, 79))
    two, second = example()
    assert two[0][0] == 81 and {i for i, end in two if end.pixel == 242} == set(range(78, 83))
    assert len(second) == 50 and second[0][:2] == (105, 4)
    assert next(end.pixel for i, n, end in second if (i, n) == (96, 1)) == 267
