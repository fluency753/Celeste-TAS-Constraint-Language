"""Joint, labelled preimages for a finite family of translations.

Coordinates are continuous and bounds half-open. The caller is responsible for
the motion branch, time, resources and collision assumptions behind each row.
This module neither interpolates controls nor certifies game feasibility.
"""
from dataclasses import dataclass
from math import ceil, isfinite


@dataclass(frozen=True)
class Box:
    left: float
    right: float
    top: float
    bottom: float

    def __post_init__(self):
        if (not all(isfinite(x) for x in (self.left, self.right, self.top, self.bottom))
                or self.left >= self.right or self.top >= self.bottom):
            raise ValueError("expected a finite nonempty half-open box")

    def contains(self, x, y):
        return self.left <= x < self.right and self.top <= y < self.bottom

    def shifted(self, dx, dy):
        return Box(self.left+dx, self.right+dx, self.top+dy, self.bottom+dy)

    def intersection(self, other):
        left, right = max(self.left, other.left), min(self.right, other.right)
        top, bottom = max(self.top, other.top), min(self.bottom, other.bottom)
        if left < right and top < bottom:
            return Box(left, right, top, bottom)
        return None

    def nearest_integer_shift(self, x, y):
        """Minimum L1 translation of (x,y) for this box, or None on a lattice hole."""
        def nearest(lo, hi):
            return min(max(ceil(lo), 0), ceil(hi)-1)
        dx = nearest(self.left-x, self.right-x)
        dy = nearest(self.top-y, self.bottom-y)
        return (dx, dy) if self.contains(x+dx, y+dy) else None


@dataclass(frozen=True)
class Branch:
    """One concrete control, its displacement and its own terminal window."""
    choice: object
    dx: float
    dy: float
    target: Box

    def __post_init__(self):
        if not isfinite(self.dx) or not isfinite(self.dy):
            raise ValueError("nonfinite displacement")

    @property
    def required(self):
        return self.target.shifted(-self.dx, -self.dy)

    def reachable(self, starts):
        return starts.shifted(self.dx, self.dy).intersection(self.target)


class Region:
    """Keep witnesses separate, even where their acceptable entry boxes overlap."""
    def __init__(self, branches):
        self.branches = tuple(branches)
        if len({b.choice for b in self.branches}) != len(self.branches):
            raise ValueError("use distinct control labels, including branch and time")

    def matches(self, x, y):
        return tuple(b.choice for b in self.branches if b.required.contains(x, y))

    def vertical(self, x):
        """Exact union on a vertical slice of this finite model; no convex hull."""
        spans = []
        for branch in self.branches:
            box = branch.required
            if box.left <= x < box.right:
                spans.append((box.top, box.bottom))
        union = []
        for lo, hi in sorted(spans):
            if union and lo <= union[-1][1]:
                union[-1] = (union[-1][0], max(hi, union[-1][1]))
            else:
                union.append((lo, hi))
        return tuple(union)

    def nearest(self, x, y):
        """Return all ties, including witnesses reaching the same shifted point."""
        found = []
        best = None
        for branch in self.branches:
            shift = branch.required.nearest_integer_shift(x, y)
            if shift is None:
                continue
            cost = abs(shift[0])+abs(shift[1])
            if best is None or cost < best:
                best, found = cost, []
            if cost == best:
                found.append((branch.choice, shift))
        return tuple(found)
