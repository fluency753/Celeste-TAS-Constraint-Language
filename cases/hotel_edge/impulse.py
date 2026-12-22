"""Conditional horizontal forecasts for a second descent.

The assumed vertical timings, active entities and grounded friction are
case hypotheses, not certified game rules. No action other than releasing
right is varied. Input indices are local to the original room.
"""
from dataclasses import dataclass

from ctcl.crossing import Platform
from ctcl.edge_step import at_top
from ctcl.physics import MAX_RUN
from ctcl.rejoin import Horizontal


ENTITY = Platform("entity", 4104, 4144, -408)
SHELF = Platform("shelf", 4080, 4168, -392)
LOWER = Platform("lower", 4168, 4184, -368)
ENTRY = Horizontal(4105, .1250062, 296.6664)


@dataclass(frozen=True)
class Projection:
    free: Horizontal
    once: Horizontal | None
    final: Horizontal | None
    support: int | None
    blocked147: bool | None
    blocked154: bool | None
    unknown: str | None


def project(releases):
    """Compare free flight, a single replaced update and conditional later contact."""
    edits = tuple(releases)
    if (len(edits) > 11 or len(set(edits)) != len(edits)
            or any(type(i) is not int or not 130 <= i <= 159 for i in edits)):
        raise ValueError("expected at most eleven distinct release positions in the window")
    moves = {i: int(i not in edits) for i in range(130,160)}
    free = ENTRY.coast(moves.values())
    once = None
    x = ENTRY
    support = blocked147 = blocked154 = None
    contact = None
    for i, move in moves.items():
        if contact is not None:
            step = at_top(contact, x, contact.top, move, True)
            if not step.supported:
                return Projection(free, once, None, support, blocked147, blocked154, "no support")
            x = step.horizontal
            contact = None
            if support is None:
                support = i
                once = x.coast(moves[j] for j in range(i+1,160))
                if once.speed <= MAX_RUN:
                    once = None
            if i == 147:
                blocked147 = step.overlaps_after
                if blocked147:
                    contact = SHELF
            elif step.overlaps_after:
                return Projection(free, once, None, support, blocked147, blocked154, "still on shelf")
        else:
            x = x.coast([move])
        if x.speed <= MAX_RUN:
            return Projection(free, once, None, support, blocked147, blocked154, "speed boundary")
        if i == 139 and ENTITY.overlaps(x.pixel):
            contact = ENTITY
        if i == 146 and support is None:
            if SHELF.overlaps(x.pixel):
                contact = SHELF
            else:
                blocked147 = False
        if i == 154 and support == 147 and not blocked147:
            blocked154 = LOWER.overlaps(x.pixel)
            if blocked154:
                contact = LOWER
    return Projection(free, free if support is None else once, x, support, blocked147, blocked154, None)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="固定原竖直分支与候选接触时刻；只计算水平预测。")
    parser.add_argument("release", type=int, nargs="*", help="在 i130..159 松向的输入号，最多 11 处")
    result = project(parser.parse_args().release)
    print("首次支撑步、两处预计受阻（None 表示不适用或未算）:",
          result.support, result.blocked147, result.blocked154)
    print("全程普通横移:", result.free)
    print("只覆盖首个支撑步:", result.once)
    print("再查后续接触:", result.final, result.unknown or "")
