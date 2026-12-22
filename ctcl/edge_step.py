"""One-step hypothesis for a falling, standing player at a static one-way top.

Only the horizontal rules and support checks are modelled. Assumptions:
ordinary gravity and friction, no jump, other colliders, input overrides,
wind or carried object. The vertical step would cross the top if unobstructed.
The early and late checks do not imply each other.
"""
from dataclasses import dataclass

from .constants import value
from .crossing import Platform
from .float32 import approach, f32, per_frame
from .physics import MAX_RUN, move_axis
from .rejoin import Horizontal


@dataclass(frozen=True)
class EdgeStep:
    supported: bool
    duck: bool
    horizontal: Horizontal
    overlaps_after: bool


def at_top(platform: Platform, start: Horizontal, feet: int, move: int, down: bool):
    """feet is the pre-update integer Y, not its continuous display value."""
    if type(feet) is not int or feet != platform.top:
        raise ValueError("requires feet at the platform top before the update")
    if type(move) is not int or move not in (-1, 0, 1) or type(down) is not bool:
        raise ValueError("expected a digital horizontal direction and a down flag")
    supported = platform.overlaps(start.pixel)
    duck = supported and down
    if supported:
        v = f32(start.speed)
        reduce = v*move > MAX_RUN
        friction = "DuckFriction" if duck else "RunReduce" if reduce else "RunAccel"
        v = approach(v, 0.0 if duck else MAX_RUN*move, per_frame(float(value(friction))))
        x, c = move_axis(start.pixel, f32(start.counter), v)
        end = Horizontal(x, c, v)
    else:
        end = start.coast((move,))
    return EdgeStep(supported, duck, end, platform.overlaps(end.pixel))
