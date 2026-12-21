"""D0. Only read the parent projections, never the change coordinates."""
from itertools import groupby, product

from ctcl.ordering import Focus, Proposal, rotate
from ctcl.relay import relays
from ctcl.retime import Retime


FOCUS = (Focus(2, 140, 181), Focus(3, 54, 89), Focus(0, 214, 234))
LIMIT = 240
STEPS = 100_000


def spans(keys):
    at = 1
    for _, run in groupby(keys):
        n = len(tuple(run))
        yield at, n
        at += n


def longest(rooms):
    options = []
    for j, keys in enumerate(rooms):
        at, length = max(spans(keys), key=lambda s: s[1])
        options.append((-length, j, at))
    return tuple(Focus(j, at, at-n-1) for n, j, at in sorted(options)[:3])


def simple(keys):
    for at, _ in spans(keys):
        i = at-1
        for n in (0, 2):
            yield at, "duration", keys[:i]+keys[i:i+1]*n+keys[i+1:]


def shifts(keys):
    # At a boundary, trade one or two inputs with the adjacent run.
    for at, _ in spans(keys):
        i = at-1
        if i:
            for n in (1, 2):
                if keys[i:i+n] == (keys[i],)*n:
                    yield at, "later", keys[:i]+keys[i-1:i]*n+keys[i+n:]
                if i >= n and keys[i-n:i] == (keys[i-1],)*n:
                    yield at, "earlier", keys[:i-n]+keys[i:i+1]*n+keys[i:]


def candidates(rooms):
    for j, keys in enumerate(rooms):
        keys = tuple(keys)
        retime = ((e.dash+1, "retime", e.apply(keys)) for e in Retime().proposals(keys))
        relay = ((e.dash+1, "relay", e.apply(keys)) for e in relays(keys))
        for at, kind, out in rotate((simple(keys), shifts(keys), retime, relay)):
            if out and out != keys:
                yield Proposal(j, at, kind, out)


def interventions(rooms):
    """按原始坐标，以段末为锚。独立于排序对照，保留重复的基准用于复核。"""
    def edit(j, changes):
        p = tuple(rooms[j])
        for end, delta in sorted(changes, reverse=True):
            if not 1 <= end <= len(p) or end+delta < 0:
                raise ValueError("越过原始输入")
            if delta < 0 and p[end+delta:end] != (p[end-1],)*(-delta):
                raise ValueError("删键跨段")
            p = p[:end+min(delta, 0)]+p[end-1:end]*max(delta, 0)+p[end:]
        return p
    for j, end in ((2, 163), (3, 61), (0, 233), (1, 202), (4, 72)):
        change = [(end, -1)] + ([(73, 1)] if j == 3 else [])
        yield "probe", j, change, edit(j, change)
    for delta in product((-1, 0, 1), repeat=4):
        change = list(zip((143, 144, 151, 163), delta))
        yield "switch", 2, change, edit(2, change)
    for end, delta in product((226, 232, 248, 251), (-2, -1, 1, 2)):
        yield "gate", 2, [(end, delta)], edit(2, [(end, delta)])
