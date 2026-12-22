import pytest

from ctcl.phase_use import Motion, Outbound


def sample(x, v=0):
    return Motion(True, x, 0, v)


IDLE = Motion(False, 0, 0, 0)
TRACK = (sample(0), sample(0), sample(0, 5), sample(1, 10), sample(2, 10))
CLOCK = Outbound(TRACK, 2, 2, 2)


def test_same_position_may_be_one_tick_behind():
    ref = CLOCK.inspect((IDLE, *TRACK[:3]))
    late = CLOCK.inspect((IDLE, *TRACK[:2]))
    assert (ref.status, ref.age, ref.gap, ref.same_sample) == ("aligned", 2, 0, True)
    assert (late.status, late.age_delta, late.gap, late.same_sample) == ("shifted", -1, 1, False)
    assert CLOCK.deadline(8) == 4
    assert Outbound(TRACK, 2, 2, 3).deadline(8) is None
    assert CLOCK.inspect((IDLE,)).status == "idle"


def test_no_extrapolation_or_assumed_activation():
    for h in ((), (None,), (IDLE, None, TRACK[1]), TRACK, (IDLE, TRACK[0], IDLE)):
        answer = CLOCK.inspect(h)
        assert answer.status == "unknown" and answer.at_use is None
    assert CLOCK.inspect((IDLE, *TRACK)).status == "beyond_table"
    off = CLOCK.inspect((IDLE, TRACK[0], sample(3), TRACK[2]))
    assert off.status == "off_track" and off.same_sample and off.at_use is None
    with pytest.raises(ValueError):
        Outbound((sample(1), sample(0)), 0, 1, 1)
    with pytest.raises(ValueError):
        Outbound(TRACK, 2, 3, 1)


def test_phase_window_changes_when_trigger_moves_even_at_one_clock():
    from cases.ridge_phase import Support

    timing = Support()
    assert timing.inspect(4874, None) == "unknown"
    assert timing.inspect(4874, 4852) == "ahead"
    assert timing.inspect(4874, 4855) == "in_window"
    assert timing.inspect(4870, 4852) == "behind"
    assert list(timing.triggers(4870)) == [4849, 4850, 4851]
    assert all(timing.inspect(4871+d, 4852+d) == "in_window" for d in range(7))
