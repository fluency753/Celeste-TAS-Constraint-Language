"""R2. A conditional flight between two rightward dream blocks, not a collision solver."""
from dataclasses import dataclass
from math import sqrt

from ctcl.constants import value
from ctcl.moments import DRAG, LOSS
from ctcl.regions import Box, Branch, Region


@dataclass(frozen=True)
class Passage:
    """Second block, adjacent ceiling bottom and right-hand ledge top, local pixels."""
    left: int
    top: int
    bottom: int
    ceiling: int
    ledge: int

    @classmethod
    def from_tiles(cls, block, solids, tile=8):
        """Read the immediately adjacent columns. Reject missing or ambiguous geometry."""
        x, y, w, h = block
        if (type(tile) is not int or tile <= 0 or not solids
                or any(type(v) is not int or v % tile for v in block)
                or x < tile or y < 0 or min(w, h) <= 0
                or y+h > len(solids)*tile or any(len(row)*tile <= x+w for row in solids)):
            raise ValueError("expected an aligned interior block")
        rows = solids[y//tile:(y+h)//tile]
        left = [r[x//tile-1] == "#" for r in rows]
        right = [r[(x+w)//tile] == "#" for r in rows]
        if (not any(left) or not any(right) or left != sorted(left, reverse=True)
                or right != sorted(right) or all(left) or all(right)):
            raise ValueError("expected a left overhang and a right ledge")
        return cls(x, y, y+h, y+tile*sum(left), y+h-tile*sum(right))

    def target(self, correction=5, height=11):
        # First horizontal crossing, one step of flat travel. Hypotheses:
        # standing body clears the lip; the exit can shift upward by <= correction.
        if type(correction) is not int or correction < 0 or height not in (6, 11):
            raise ValueError("expected a nonnegative correction and known body height")
        near = self.left-3.5
        lo = max(self.top+.5, self.ceiling+height-.5)
        hi = min(self.bottom+height-.5, self.ledge+correction+.5)
        if lo >= hi:
            return None
        return Box(near, near+float(value("DashSpeed")/60), lo, hi)


@dataclass(frozen=True)
class Timing:
    ordinary: int
    jump: int
    flat: int
    release: int = 0

    def __post_init__(self):
        n, k, j = self.ordinary, self.jump, self.release
        if (any(type(i) is not int for i in (n, k, self.flat, j))
                or not 10 <= n <= 18 or not 1 <= k <= 6 or not 1 <= self.flat <= 10
                or not 0 <= j <= n or j == k):
            raise ValueError("outside the declared double-jump branch")

    def displacement(self, vx=280):
        """Relative to the first exit, excluding freezes. No intermediate obstacles.

        The second jump and diagonal inheritance are case assumptions, not verified
        contracts. The ordinary drag and release loss come from the repository model.
        """
        n, k, j = self.ordinary, self.jump, self.release
        boost = value("JumpHBoost")
        loss = LOSS if j else 0
        v = vx + boost - DRAG*n - loss
        if vx - DRAG*n - loss <= value("MaxRun") or v <= value("DashSpeed")/sqrt(2):
            raise ValueError("may leave overspeed or lose diagonal inheritance")
        run = vx*n - DRAG*n*(n+1)/2 + boost*(n-k+1) - loss*(n-j+1)
        diag = 10*v + value("EndDashSpeed")/sqrt(2)
        dx = (float(run)+diag+float(value("DashSpeed"))*self.flat)/60
        falling = max(0, n-k+1-12)
        rise = (-value("JumpSpeed")*n - value("Gravity")*falling*(falling+1)/120)/60
        up = (10*value("DashSpeed")+value("EndDashSpeed")*value("EndDashUpMult"))/(60*sqrt(2))
        return dx, -float(rise)-up

    def checks(self, target, x, y, vx=280):
        dx, dy = self.displacement(vx)
        enough = x >= target.left-dx
        first = enough and x < target.right-dx
        exit_ok = y < target.bottom-dy
        return {"distance": enough, "first": first, "old": enough and exit_ok,
                "exit": first and exit_ok, "joint": first and exit_ok and y >= target.top-dy}


def timings(elapsed, single=False):
    """Elapsed room ticks from first exit to second entry, not number of inputs."""
    if type(elapsed) is not int or elapsed <= 0:
        raise ValueError("expected a positive clock difference")
    for k in range(1, 7):
        for n in range(10, 19):
            flat = elapsed-n-13
            if 1 <= flat <= 10:
                for j in range(1, n+1) if single else (0,):
                    if j != k:
                        yield Timing(n, k, flat, j)


def region(passage, elapsed, *, single=False, correction=5, height=11, vx=280):
    target = passage.target(correction, height)
    if target is None:
        return Region(())
    return Region(Branch(t, *t.displacement(vx), target) for t in timings(elapsed, single))
