from dataclasses import replace
from itertools import product

import pytest

from ctcl.occupancy import Corridor, preserve
from ctcl.rejoin import Horizontal
from ctcl.translate import Observation, partition


def flight(bits, sign):
    states = [Horizontal(2, .21, sign*225)]
    for bit in bits:
        states.append(states[-1].coast([sign*bit]))
    return states


@pytest.mark.parametrize("sign", [-1, 1])
def test_one_span_two_questions_and_inverse(sign):
    original = (1, 0, 0, 1, 1, 1)
    states = flight(original, sign)
    frames = [Observation(i, s.pixel+s.counter, 0, s.speed, 0, "Normal", 1, False)
              for i, s in enumerate(states)]
    keys = [("L" if sign < 0 else "R") if bit else "" for bit in original]
    span, = partition(keys, frames[1:], frames[0])[0]
    pixels = [s.pixel for s in states[1:]]
    observed = set()
    for bits in product((0, 1), repeat=len(keys)):
        flips = [i for i, (a,b) in enumerate(zip(original, bits), 1) if a != b]
        band, speed = preserve(span, frames[1:], pixels, iter(flips))
        actual = flight(bits, sign)[1:]
        assert speed == (abs(actual[-1].speed-states[-1].speed) < .01)
        observed.add((band.contains(), speed))
        for shift in (-1, 0, 1):
            if band.contains(shift) is not None:
                assert band.contains(shift) == all(p == s.pixel+shift for p,s in zip(pixels,actual))
        for bound, i in ((band.low, band.lower_input), (band.high, band.upper_input)):
            assert abs(actual[i-1].pixel+actual[i-1].counter+bound-pixels[i-1]) == pytest.approx(.5, abs=.001)
    assert {(False,True), (True,False)} <= observed
    assert preserve(span, frames[1:], [None]*6, [1]) == (None, False)
    slow = replace(frames[-1], vx=95)
    assert preserve(span, frames[1:-1]+[slow], pixels, [1]) == (None, None)
    with pytest.raises(ValueError):
        preserve(span, frames[1:], pixels[:-1], [])
    with pytest.raises(ValueError):
        preserve(span, frames[1:], [99]+pixels[1:], [])


def test_tie_and_conflicting_bounds():
    window = Corridor(-.1, .4, 2, 5)
    assert window.contains(-.1) is None and window.contains(.405) is None
    assert window.contains(.6) is False and window.contains() is True
    assert Corridor(.2, -.1, 5, 3).contains() is False
    with pytest.raises(ValueError):
        window.contains(margin=-.1)
