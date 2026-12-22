"""Locate potential one-way crossings from integer observations, not rounded displays.

The projection assumes the old vertical motion up to the first contact and
ordinary horizontal movement. Collision timing is a hypothesis checked by replay.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Platform:
    label: str
    left: int
    right: int
    top: int

    def __post_init__(self):
        if (not self.label or any(type(n) is not int for n in (self.left, self.right, self.top))
                or self.left >= self.right):
            raise ValueError("expected a labelled, nonempty integer platform")

    def overlaps(self, center):
        if type(center) is not int:
            raise ValueError("supply the integer center, not a rounded display")
        return center+4 > self.left and center-4 < self.right

    def clearances(self, x):
        """Signed margins for staying left or right; ties require integer replay."""
        return self.left-3.5-x, x-(self.right+3.5)


@dataclass(frozen=True)
class Crossing:
    step: int
    platform: Platform
    left_margin: float
    right_margin: float


def crossings(platforms, samples, radius=12):
    """samples: (integer X, X counter, integer feet Y, reported ground).

    Include the pre-step sample. Step 1 is the first input that can be varied.
    Preserve simultaneous candidates; this does not resolve collision order.
    """
    samples = tuple(samples)
    platforms = tuple(platforms)
    if len(samples) < 2 or type(radius) is not int or radius < 0:
        raise ValueError("expected a pre-step sample and a nonnegative radius")
    for x, c, y, ground in samples:
        if type(x) is not int or type(y) is not int or not -.5 <= c <= .5 or type(ground) is not bool:
            raise ValueError("missing or invalid collision observation")
    result = []
    for i, ((_, _, y0, g0), (x, c, y, g)) in enumerate(zip(samples, samples[1:]), 1):
        if g or g0:
            continue
        for p in platforms:
            if y0 <= p.top < y and min(abs(x+c-p.left), abs(x+c-p.right)) <= radius:
                result.append(Crossing(i, p, *p.clearances(x+c)))
    return tuple(result)
