"""Split ideal overspeed endpoints by named, intermediate clearance tests.

The original path supplies the continuous X at each read. A changed input is
projected relative to it, assuming ordinary motion all the way through. Later
checks after a failed clearance are counterfactual, not collision simulation.
"""
from collections import defaultdict
from fractions import Fraction

from .moments import DT, LOSS, Flight


def _number(value):
    if type(value) not in (str, int, float, Fraction):
        raise ValueError("use a finite number or fraction")
    try:
        return Fraction(str(value))
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError("use a finite number or fraction") from exc


def _tests(reads, original, direction):
    table = defaultdict(list)
    if not isinstance(reads, (tuple, list)) or len(reads) > 6:
        raise ValueError("at most six intermediate reads")
    last = 0
    names = set()
    for r in reads:
        if not isinstance(r, dict) or set(r) != {"name", "step", "x", "side", "clear"}:
            raise ValueError("each read needs name, step, x, side and clear")
        name, step, side, clear = r["name"], r["step"], r["side"], r["clear"]
        if not isinstance(name, str) or not name or name in names:
            raise ValueError("use distinct nonempty names")
        if type(step) is not int or not max(1,last) <= step <= len(original):
            raise ValueError("put the reads in chronological order, starting at step one")
        if side not in ("left", "right") or type(clear) is not int:
            raise ValueError("expected left or right and an integer center boundary")
        names.add(name)
        last = step
        sign = 1 if side == "right" else -1
        base = sum((step-i)*bit for i, bit in enumerate(original[:step]))
        margin = sign*(_number(r["x"])-clear) + Fraction(1,2)
        # Half-pixel ties depend on the integer move, not on the displayed X.
        values = []
        for w in range(step*(step+1)//2+1):
            distance = margin - sign*direction*LOSS*DT*(w-base)
            values.append(None if distance == 0 else distance > 0)
        table[step].append(values)
    return table


def groups(original, vx, limit, reads):
    """Map (release count, total weight, verdicts) to (multiplicity, first bit mask).

    All steps are variable. One means release; the earliest step is the high bit.
    No two groups, or members of a group, are interchangeable for actual replay.
    """
    if (not isinstance(original, (tuple, list)) or not 1 <= len(original) <= 30
            or any(type(b) is not int or b not in (0, 1) for b in original)
            or type(limit) is not int or not 0 <= limit <= len(original)):
        raise ValueError("expected 1..30 release bits and a valid release limit")
    steps = len(original)
    speed = _number(vx)
    Flight(0, abs(speed), steps, tuple(range(steps)), release_limit=max(sum(original), limit))
    tests = _tests(reads, original, 1 if speed > 0 else -1)
    layer = {(0, 0, ()): (1, 0)}
    for step in range(1, steps+1):
        checks = tests.get(step)
        out = {}
        for (k, w, flags), (count, mask) in layer.items():
            for bit in (0, 1):
                if k+bit > limit:
                    continue
                # Each existing release costs one more step of area, as does a new one.
                weight = w+k+bit
                marks = flags + tuple(t[weight] for t in checks) if checks else flags
                key = (k+bit, weight, marks)
                candidate = 2*mask+bit
                n, best = out.get(key, (0, candidate))
                out[key] = (n+count, min(candidate, best))
        layer = out
    return layer


def query(arg):
    original, reads = arg["original"], arg["reads"]
    samples = arg.get("samples", 3)
    if type(samples) is not int or not 0 <= samples <= 100:
        raise ValueError("samples must be between zero and one hundred")
    rows = groups(original, arg["vx"], arg["limit"], reads)
    by_end = defaultdict(list)
    total = ties = 0
    for (k,w,flags), (count,mask) in rows.items():
        by_end[k,w].append((mask,count,flags))
        total += count
        ties += count if None in flags else 0
    split = sorted(pair for pair, branches in by_end.items() if len(branches) > 1)
    examples = []
    for k,w in split[:samples]:
        branches = []
        for mask,count,flags in sorted(by_end[k,w]):
            release = [i for i in range(1,len(original)+1) if mask & (1 << (len(original)-i))]
            branches.append(dict(count=count, release=release, verdicts=list(flags)))
        examples.append(dict(k=k, w=w, branches=branches))
    return dict(patterns=total, endpoints=len(by_end), classes=len(rows), split=len(split),
                with_ties=ties, names=[r["name"] for r in reads], examples=examples,
                note="同一理想末状态不一定经过同一边界。null 为半格待核。换分支后其余判断只是假想投影。")
