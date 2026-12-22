"""A measured, one-direction device clock. Not a global law for moving solids.

Time counts actual device updates. The start of motion has age 0. Position
samples are AFTER the same update as the actor observation. Supply one device
per trace, already identified by the caller. No prediction past the table.
"""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Motion:
    active: bool
    x: int
    y: int
    speed: float

    def __post_init__(self):
        if (type(self.active) is not bool or type(self.x) is not int or type(self.y) is not int
                or not isfinite(self.speed)):
            raise ValueError("expected observed status, integer coordinates and finite speed")


@dataclass(frozen=True)
class Phase:
    status: str
    age: int | None = None
    age_delta: int | None = None
    same_sample: bool | None = None
    at_use: int | None = None
    gap: int | None = None


@dataclass(frozen=True)
class Outbound:
    """A measured timeline for one particular first outward motion to the right."""
    samples: tuple[Motion, ...]
    checkpoint: int
    lead: int
    required_x: int

    def __post_init__(self):
        if (any(type(i) is not int for i in (self.checkpoint, self.lead, self.required_x))
                or self.lead < 0 or not 0 <= self.checkpoint <= self.checkpoint+self.lead < len(self.samples)
                or not all(isinstance(s, Motion) and s.active for s in self.samples)):
            raise ValueError("expected an observed active interval through the use event")
        if any(a.x > b.x or a.y != b.y for a, b in zip(self.samples, self.samples[1:])):
            raise ValueError("not a rightward horizontal first pass")

    def deadline(self, use_update):
        """Latest trigger under the sampled table, or None if it never reached X."""
        if type(use_update) is not int:
            raise ValueError("expected an integer update number")
        return next((use_update-age for age, s in enumerate(self.samples) if s.x >= self.required_x), None)

    def inspect(self, history):
        """Inspect a prefix ending at the checkpoint; include idle lead-in.

        A missing sample, a mid-flight recording or a second activation does not
        establish the age. An observed idle prefix says nothing about later motion.
        """
        rows = tuple(history)
        if not rows or any(not isinstance(r, Motion) for r in rows) or rows[0].active:
            return Phase("unknown")
        first = next((i for i, s in enumerate(rows) if s.active), None)
        if first is None:
            return Phase("idle", same_sample=False)
        if not all(s.active for s in rows[first:]):
            return Phase("unknown")
        age = len(rows)-first-1
        delta = age-self.checkpoint
        same = rows[-1] == self.samples[self.checkpoint]
        if age >= len(self.samples) or rows[first:] != self.samples[:age+1]:
            return Phase("off_track", age, delta, same)
        if age+self.lead >= len(self.samples):
            return Phase("beyond_table", age, delta, same)
        x = self.samples[age+self.lead].x
        return Phase("aligned" if delta == 0 else "shifted", age, delta, same, x, self.required_x-x)
