from dataclasses import replace
from itertools import product

import pytest

from ctcl.physics import air_step_x, move_axis
from ctcl.translate import Observation, draft, partition


def flight(moves, direction=1, speed=280):
    x, c, v = 0, 0., direction*speed
    frames = [Observation(0, x, 0, v, 0, "Normal", 1, False)]
    keys = []
    for i, m in enumerate(moves, 1):
        keys.append(("R" if direction == 1 else "L") if m else "")
        v = air_step_x(v, direction*m)
        x, c = move_axis(x, c, v)
        frames.append(Observation(i, x+c, 0, v, 0, "Normal", 1, False))
    return keys, frames[1:], frames[0]


@pytest.mark.parametrize("direction", [-1, 1])
def test_moments_reproduce_interventions_and_do_not_claim_an_event(direction):
    old = (1, 1, 0, 1, 1)
    keys, frames, entry = flight(old, direction)
    spans, events, edges = partition(keys, frames, entry)
    assert len(spans) == 1 and not events and [e["i"] for e in edges] == [3, 4]
    span = spans[0]
    assert span.weights == 3 and span.releases == (3,)
    for moves in product((0, 1), repeat=5):
        _, actual, _ = flight(moves, direction)
        flips = [i for i, (u, v) in enumerate(zip(moves, old), 1) if u != v]
        dx, dv = span.project(frames, flips)
        assert dx == pytest.approx(actual[-1].x-frames[-1].x, abs=.001)
        assert dv == pytest.approx(actual[-1].vx-frames[-1].vx, abs=.001)
    with pytest.raises(ValueError):
        span.difference((1, 1))


def test_translation_keeps_missing_anchor_freeze_and_consumer():
    keys, frames, entry = flight((1,)*6)
    frames[4] = replace(frames[4], state="Dash", dashes=0)
    frames[5] = frames[4]
    result = draft(keys, frames)
    assert [(r["kind"],r["first"],r["last"]) for r in result["segments"]] == [
        ("no_entry",1,1), ("air_x",2,4), ("special_state",5,5), ("clock_held",6,6)]
    assert result["segments"][1]["next_event"] == 5 and result["events"][0]["before"][2] == 1
    assert result["segments"][0]["before"] is None and result["key_changes"] == []
    with pytest.raises(ValueError):
        partition(keys, frames[:-1], entry)
    with pytest.raises(ValueError):
        partition(keys, frames[:2]+frames[3:]+frames[-1:], entry)


def test_marginal_speed_and_external_motion_are_not_projected():
    keys, frames, entry = flight((1,)*3, speed=107)
    spans, _, _ = partition(keys, frames, entry)
    assert spans[0].project(frames, [3]) is None
    frames[-1] = replace(frames[-1], x=frames[-1].x+1)
    assert draft(keys, frames, entry)["segments"][-1]["kind"] == "extra_movement"
