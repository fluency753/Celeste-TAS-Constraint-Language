"""Which individual controls can change while the declared reads still hold?"""
from math import prod

from ctcl.constants import value
from ctcl.float32 import approach, f32, per_frame
from ctcl.physics import air_step_x, move_axis
from ctcl.read_window import Window

from . import reads


def shift(state, move):
    pixel, counter, speed = state
    speed = air_step_x(speed, move)
    return (*move_axis(pixel, counter, speed), speed)


NORMAL = float(value("MaxFall"))
FAST = float(value("FastMaxFall"))
ACCEL = per_frame(float(value("FastMaxAccel")))
GRAVITY = per_frame(float(value("Gravity")))


def fall(state, down):
    pixel, counter, speed, cap = state
    cap = approach(cap, FAST if down else NORMAL, ACCEL)
    speed = approach(speed, cap, GRAVITY)
    return (*move_axis(pixel, counter, speed), speed, cap)


def _status(state, limits, margin):
    pos = state[0] + state[1]
    lo, hi = limits["low"], limits["high"]
    d = min(pos - lo if lo is not None else float("inf"),
            hi - pos if hi is not None else float("inf"))
    return "outside" if d < -margin else "unknown" if d <= margin else "inside"


def solve_axis(start, steps, limits, axis, margin=.001, limit=400_000):
    """Only merge equal simulated-axis states. Counts include all histories.

    A witness in each nonempty terminal state suffices to sample final X, but
    not to tell which earlier moves were possible. Trace all live edges back.
    """
    if axis not in ("x","y") or type(steps) is not int or not 1 <= steps <= 20:
        raise ValueError("choose x or y and 1..20 updates")
    if type(limit) is not int or limit < 1 or not 0 <= margin < .5:
        raise ValueError("invalid layer cap or margin")
    if (len(start) != (3 if axis=="x" else 4) or type(start[0]) is not int
            or not -.5 <= start[1] <= .5 or any(not -1000 <= n <= 1000 for n in start[2:])):
        raise ValueError("expected an integer, a counter and measured speeds")
    if axis=="y" and any(not NORMAL <= n <= FAST for n in start[2:]):
        raise ValueError("only fast descent without wall slide")
    initial = (start[0], *map(f32, start[1:]))
    step, moves = (shift, (-1,0,1)) if axis=="x" else (fall, (False,True))
    layers = [{initial: (1,None,None)}]
    for i in range(steps):
        next_layer = {}
        for state, (n,_,_) in layers[-1].items():
            for m in moves:
                dest = step(state,m)
                count, parent, first = next_layer.get(dest, (0,state,m))
                next_layer[dest] = (n+count,parent,first)
                if len(next_layer)>limit:
                    return dict(status="incomplete", at=i+1, count=None, uncertain=None)
        layers.append(next_layer)

    def prefix(state, depth):
        path = []
        for j in range(depth,0,-1):
            _,state,m = layers[j][state]
            path.append(m)
        return tuple(reversed(path))

    live = {}
    count = uncertain = 0
    for state,(n,_,_) in layers[-1].items():
        status = _status(state,limits,margin)
        if status=="inside":
            count += n
            live[state] = ()
        elif status=="unknown":
            uncertain += n
    ordered = sorted(live, key=lambda s:(s[0]+s[1],s))
    size = min(32,len(ordered))
    samples = [prefix(ordered[i*(len(ordered)-1)//max(1,size-1)],steps) for i in range(size)]
    choices = [dict() for _ in range(steps)]
    for j in range(steps-1,-1,-1):
        before = {}
        for state in layers[j]:
            for move in moves:
                child = step(state, move)
                if child not in live:
                    continue
                path = (move,) + live[child]
                before.setdefault(state,path)
                if move not in choices[j]:
                    choices[j][move] = prefix(state,j)+path
        live = before
    # A union of supported bits is not a Cartesian product of valid actions.
    representatives = list(dict.fromkeys(seq for row in choices for seq in row.values()))
    return dict(status="complete", count=count, uncertain=uncertain, states=len(ordered),
                peak=max(map(len,layers)), choices=[sorted(row) for row in choices],
                witnesses=representatives, samples=samples)


def prepare(horizontal, vertical, steps, *, release_corner=False, limit=400_000):
    """Combine independent axes only for this fast, free approach branch."""
    window = Window(reads(), omit=["corner"] if release_corner else [])
    y = solve_axis(vertical,steps,window.bounds["y"],"y",limit=limit)
    out = dict(y=y, x=None, count=None, uncertain=None, witnesses=[])
    if y["status"]=="incomplete":
        return dict(out,status="incomplete")
    if not y["count"] and not y["uncertain"]:
        return dict(out,status="empty",count=0,uncertain=0)
    x = solve_axis(horizontal,steps,window.bounds["x"],"x",limit=limit)
    out.update(x=x)
    if x["status"]=="incomplete":
        return dict(out,status="incomplete")
    count = x["count"]*y["count"]
    uncertain = prod(axis["count"]+axis["uncertain"] for axis in (x,y))-count
    if count:
        samples = [(seq,y["witnesses"][0]) for seq in x["witnesses"]+x["samples"]]
        samples += [(x["witnesses"][0],seq) for seq in y["witnesses"]]
        out["witnesses"] = list(dict.fromkeys(samples))
    status = "found" if count else "unknown" if uncertain else "empty"
    return dict(out,status=status,count=count,uncertain=uncertain)
