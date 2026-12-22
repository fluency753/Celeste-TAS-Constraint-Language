"""Draft horizontal relations from one visible visit. Never infer author intent.

Input indices are one-based. Observations are after an input; a visit may
optionally supply the observation just before input one. A matching trace is
only evidence about the reference motion, not a guarantee after an edit.
"""
from dataclasses import asdict, dataclass
from itertools import groupby
from math import isfinite

from .float32 import DT, f32
from .moments import LOSS
from .physics import MAX_RUN, air_step_x


@dataclass(frozen=True)
class Observation:
    tick: int
    x: float
    y: float
    vx: float
    vy: float
    state: str
    dashes: int
    ground: bool

    def __post_init__(self):
        if (type(self.tick) is not int or self.tick < 0 or type(self.dashes) is not int or self.dashes < 0
                or type(self.ground) is not bool or not isinstance(self.state, str) or not self.state
                or any(type(n) not in (int, float) or not isfinite(n) for n in (self.x, self.y, self.vx, self.vy))):
            raise ValueError("expected a complete visible observation")

    @property
    def signature(self):
        return self.state, self.ground, self.dashes


def _motion(prev, now, keys):
    if prev is None:
        return "no_entry", 0
    if now.tick == prev.tick:
        return "clock_held", 0
    if prev.state != "Normal" or now.state != "Normal":
        return "special_state", 0
    if prev.ground or now.ground or prev.dashes != now.dashes:
        return "ground_or_stock", 0
    sign = 1 if prev.vx > 0 else -1
    if min(sign*prev.vx, sign*now.vx) <= MAX_RUN:
        return "not_overspeed", 0
    move = int("R" in keys)-int("L" in keys)
    if move == -sign or set(keys)-set("LRUDJKGH"):
        return "other_input", 0
    if abs(air_step_x(f32(prev.vx), move)-now.vx) > .002:
        return "velocity_change", 0
    if abs(now.x-prev.x-f32(f32(now.vx)*DT)) > .002:
        return "extra_movement", 0
    return "air_x", sign


@dataclass(frozen=True)
class Span:
    first: int
    last: int
    kind: str
    direction: int
    releases: tuple[int, ...]
    next_event: int | None

    @property
    def weights(self):
        return sum(self.last-i+1 for i in self.releases)

    def difference(self, flips, until=None):
        """Ideal delta (X,VX) from toggling forward at distinct absolute inputs."""
        which = tuple(flips)
        end = self.last if until is None else until
        if (self.kind != "air_x" or not self.first <= end <= self.last
                or any(type(i) is not int or not self.first <= i <= self.last for i in which)
                or len(set(which)) != len(which)):
            raise ValueError("edits must stay within one projected span")
        count = weight = 0
        for i in which:
            if i <= end:
                delta = -1 if i in self.releases else 1
                count += delta
                weight += delta*(end-i+1)
        return float(-self.direction*LOSS*weight/60), float(-self.direction*LOSS*count)

    def project(self, frames, flips):
        """Use the reference as origin. Leave the model at the speed boundary."""
        flips = tuple(flips)
        dx, dv = self.difference(flips)
        for i in range(self.first, self.last+1):
            if self.direction*(frames[i-1].vx+self.difference(flips, i)[1]) <= MAX_RUN:
                return None
        return dx, dv


def partition(keys, frames, entry=None):
    """Return every segment and all visible changes, including the unmodelled spans."""
    if not keys or len(keys) != len(frames) or (entry is not None and entry.tick != 0):
        raise ValueError("need matching inputs and observations with a local clock")
    labels, changes, key_edges = [], [], []
    prev = entry
    for i, (buttons, now) in enumerate(zip(keys, frames), 1):
        if (not isinstance(buttons, str) or len(set(buttons)) != len(buttons)
                or set("LR") <= set(buttons) or set("UD") <= set(buttons)):
            raise ValueError("expected distinct digital keys")
        if now.tick-(prev.tick if prev else 0) not in (0, 1):
            raise ValueError("noncontiguous input clocks")
        labels.append(_motion(prev, now, buttons))
        if prev is not None and prev.signature != now.signature:
            changes.append(dict(i=i, tick=now.tick, before=prev.signature, after=now.signature))
        if i > 1 and buttons != keys[i-2]:
            key_edges.append(dict(i=i, pressed=sorted(set(buttons)-set(keys[i-2])),
                                  released=sorted(set(keys[i-2])-set(buttons))))
        prev = now
    first = 1
    segments = []
    for (kind, direction), rows in groupby(labels):
        last = first + sum(1 for _ in rows)-1
        forward = "R" if direction > 0 else "L"
        released = tuple(i for i in range(first, last+1) if forward not in keys[i-1]) if direction else ()
        event = next((e["i"] for e in changes if e["i"] > last), None)
        segments.append(Span(first, last, kind, direction, released, event))
        first = last+1
    return segments, changes, key_edges


def draft(keys, frames, entry=None):
    """Compact facts and candidate relations. No goal, equivalence or hard pruning."""
    spans, changes, key_edges = partition(keys, frames, entry)
    sections = []
    for span in spans:
        before = frames[span.first-2] if span.first > 1 else entry
        after = frames[span.last-1]
        row = asdict(span)
        row.update(before=asdict(before) if before else None, after=asdict(after))
        if span.direction:
            row.update(count=len(span.releases), weight=span.weights, dx=after.x-before.x,
                       scope="ordinary horizontal overspeed; actual events and suffix require replay")
        sections.append(row)
    return dict(inputs=len(keys), segments=sections, events=changes, key_changes=key_edges)
