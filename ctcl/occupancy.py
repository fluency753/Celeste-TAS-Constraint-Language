"""Two different uses of one ordinary-air span. No contact or sufficiency claim."""
from dataclasses import dataclass
from math import isfinite

from .translate import Span


@dataclass(frozen=True)
class Corridor:
    """Open bounds on a constant world-X translation, with their limiting inputs.

    A reversed interval is an ideal conflict. Half-pixel ties require replay,
    even if the two bounds coincide. The start offset is not a reachable input.
    """
    low: float
    high: float
    lower_input: int
    upper_input: int

    def contains(self, offset=0., margin=.01):
        if (any(type(x) not in (int, float) or not isfinite(x) for x in (offset, margin))
                or not 0 <= margin < .5):
            raise ValueError("expected a finite offset and a margin in [0, .5)")
        distance = min(offset-self.low, self.high-offset)
        if abs(distance) <= margin:
            return None
        return distance > 0


def preserve(span: Span, frames, pixels, flips):
    """Return (entry-X corridor for all original pixels, same terminal VX).

    Frames and integer centers are visit-aligned, after each input. Missing
    centers disable only the position query. Both answers assume the ordinary
    branch continues and the entry velocity is fixed. None means unknown.
    """
    if not 1 <= span.first <= span.last <= len(frames) or len(pixels) != len(frames):
        raise ValueError("need a full visit and aligned integer centers")
    flips = tuple(flips)
    end = span.project(frames, flips)
    if end is None:
        return None, None
    same_speed = abs(end[1]) <= .01
    low, high = -float("inf"), float("inf")
    for i in range(span.first, span.last+1):
        x = frames[i-1].x
        pixel = pixels[i-1]
        if pixel is None:
            return None, same_speed
        if type(pixel) is not int or abs(x-pixel) > .51:
            raise ValueError("integer center and continuous position disagree")
        dx, _ = span.difference(flips, i)
        # pixel - .5 < x + dx + offset < pixel + .5 at every read.
        center = pixel-x-dx
        if center-.5 > low:
            low, lower_input = center-.5, i
        if center+.5 < high:
            high, upper_input = center+.5, i
    return Corridor(low, high, lower_input, upper_input), same_speed
