"""Compare a suffix relative to a witnessed event, then ask where to adjust X.

The declared events are route assumptions, not necessary conditions for success.
Horizontal projection uses the ordinary airborne branch in results/verify/physics.md.
It does not predict contacts, timers, freezes or a successful continuation.
"""
from dataclasses import dataclass
from math import isfinite

from .float32 import f32
from .physics import air_step_x, move_axis
from .pulse import Pulse, pulses


@dataclass(frozen=True)
class Sample:
    """One input, sampled after the update. Include inputs that do not advance time."""
    tick: int
    events: tuple[str, ...]

    def __post_init__(self):
        if type(self.tick) is not int or self.tick < 0 or any(not e for e in self.events):
            raise ValueError("invalid timestamp or event")


@dataclass(frozen=True)
class Requirement:
    event: str
    inputs: int
    ticks: int


@dataclass(frozen=True)
class Check:
    status: str
    matched: int
    expected: Requirement | None = None
    observed: Sample | None = None


@dataclass(frozen=True)
class Chain:
    """An ordered slice of the original trace; input numbers are one-based."""
    anchor: str
    needs: tuple[Requirement, ...]

    def __post_init__(self):
        if not self.anchor or not self.needs:
            raise ValueError("select an anchor and subsequent events")
        last = clock = 0
        for r in self.needs:
            if (not r.event or type(r.inputs) is not int or type(r.ticks) is not int
                    or r.inputs <= last or r.ticks < clock):
                raise ValueError("requirements are not in time order")
            last, clock = r.inputs, r.ticks

    @classmethod
    def capture(cls, samples, start, anchor, marks):
        """marks contains explicit (input, event) pairs, even for repeated names."""
        if type(start) is not int or not 1 <= start <= len(samples) or anchor not in samples[start-1].events:
            raise ValueError("missing reference anchor")
        needs = []
        for i, name in marks:
            if type(i) is not int or not start < i <= len(samples) or name not in samples[i-1].events:
                raise ValueError("missing reference event")
            needs.append(Requirement(name, i-start, samples[i-1].tick-samples[start-1].tick))
        return cls(anchor, tuple(needs))

    def check(self, samples, start):
        """A truncated trace or absent anchor cannot establish a mismatch."""
        if type(start) is not int or start < 1:
            raise ValueError("expected one-based anchor")
        if start > len(samples) or self.anchor not in samples[start-1].events:
            return Check("unknown", 0)
        tick = samples[start-1].tick
        for n, request in enumerate(self.needs):
            i = start + request.inputs
            if i > len(samples):
                return Check("unknown", n, request)
            row = samples[i-1]
            relative = Sample(row.tick-tick, row.events)
            if request.event not in row.events or relative.tick != request.ticks:
                return Check("mismatch", n, request, relative)
        return Check("matched", len(self.needs))


@dataclass(frozen=True)
class Horizontal:
    pixel: int
    counter: float
    speed: float

    def __post_init__(self):
        if type(self.pixel) is not int or not -.5 <= self.counter <= .5 or not isfinite(self.speed):
            raise ValueError("expected integer X, half-pixel counter and finite VX")

    def coast(self, moves):
        """Each move is one ordinary airborne update. No update on frozen inputs."""
        x, c, v = self.pixel, f32(self.counter), f32(self.speed)
        for m in moves:
            if type(m) is not int or m not in (-1, 0, 1):
                raise ValueError("expected a horizontal direction")
            v = air_step_x(v, m)
            x, c = move_axis(x, c, v)
        return Horizontal(x, c, v)

    def entry_offsets(self, low, high):
        """Integer translations of the start reaching [low, high] for this endpoint.

        Only follows from translation invariance on this collision-free branch.
        Nothing here establishes that the translated start is attainable.
        """
        if type(low) is not int or type(high) is not int or low > high:
            raise ValueError("expected a closed pixel interval")
        return low-self.pixel, high-self.pixel


@dataclass(frozen=True)
class Option:
    edit: Pulse
    end: Horizontal

    def rank(self, target):
        dx = self.end.pixel-target.pixel
        return (abs(dx), abs(dx+self.end.counter-target.counter), self.edit.width, self.edit.offset)


def releases(start, steps, target, max_width=1, direction=1, launch=None):
    """Rank all single-release runs, including the unmodified case; never filter.

    Normally start precedes the first free update. With launch=(held, released),
    the first input is exceptional: supply separately measured post-launch states
    instead of extrapolating an air formula through the jump. Offsets include it.
    """
    if type(direction) is not int or direction not in (-1, 1):
        raise ValueError("expected a forward direction")
    if launch is not None:
        if start is not None or len(launch) != 2 or not all(isinstance(s, Horizontal) for s in launch):
            raise ValueError("supply only the two measured launch states")
    elif not isinstance(start, Horizontal):
        raise ValueError("missing start")
    out = []
    for p in pulses(steps, ("",), max_width):
        moves = tuple(0 if p.offset <= i < p.offset+p.width else direction for i in range(steps))
        end = (start.coast(moves) if launch is None
               else launch[int(moves[0] == 0)].coast(moves[1:]))
        out.append(Option(p, end))
    return sorted(out, key=lambda opt: opt.rank(target))
