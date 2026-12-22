"""Static terrain observations for checking a proposed descent.

No collision solver: a boundary is not proof of contact. A missing read is
different from a complete scan containing no candidate in the given radius.
"""
from .crossing import Platform


def exposed_tops(solids, x, y, tile=8):
    """Merge consecutive solid tiles whose top edge is exposed."""
    if (not isinstance(solids, (tuple, list)) or not solids or not solids[0]
            or any(type(v) is not int for v in (x, y, tile)) or tile < 1
            or any(not isinstance(row, str) or len(row) != len(solids[0])
                   or set(row)-set(".#") for row in solids)):
        raise ValueError("expected a rectangular .# grid with integer origin and positive scale")
    for j, row in enumerate(solids):
        above = solids[j-1] if j else "."*len(row)
        start = None
        for i, (cell, prev) in enumerate(zip(row+".", above+".")):
            if cell == "#" and prev != "#":
                if start is None:
                    start = i
            elif start is not None:
                yield Platform(f"tile:{start}:{j}", x+tile*start, x+tile*i, y+tile*j)
                start = None


def descent_checks(samples, surfaces, radius=12):
    """Check the start and end poses at each downward crossing.

    samples[k] = (integer X, X remainder, integer feet Y, reported ground).
    The first sample is the end of input one. Only consecutive known poses
    are checked. No surface beyond the radius is ruled out for other inputs.
    """
    if type(radius) is not int or radius < 0:
        raise ValueError("invalid edge radius")
    surfaces = tuple(surfaces)
    result = []
    missing = []
    for i, (before, after) in enumerate(zip(samples, samples[1:]), 2):
        if before is None or after is None:
            missing.append(i)
            continue
        x0, c0, y0, _ = before
        x, c, y, ground = after
        if y <= y0:
            continue
        for kind, p in surfaces:
            if not y0 <= p.top < y:
                continue
            if min(abs(u-v) for u in (x0+c0, x+c) for v in (p.left, p.right)) > radius:
                continue
            l, r = p.clearances(x+c)
            result.append(dict(input=i, kind=kind, label=p.label, top=p.top,
                               before_at_top=y0==p.top, before_overlap=p.overlaps(x0),
                               ground=ground, after_overlap=p.overlaps(x), after_x=x,
                               clear_left=p.left-4, clear_right=p.right+4,
                               left_margin=l, right_margin=r))
    return dict(boundaries=result, missing=missing)
