"""Invert named integer reads along a fixed displacement branch.

The continuous center at a read is start[axis] + shift. Integer bounds are
inclusive, ties are unresolved. No assertion that the branch, displacement or
new start can be realized. Conditions are not instructions to discard trials.

Omitting a read withdraws the requirement, not only its limits. A read may list
in "provides" what later reads rely on it for; those reads become unknown.
An omitted read that says nothing, or names what no later read depends on, is
reported as unlinked instead of being assumed harmless.
"""
from math import isfinite


def _number(x):
    return type(x) in (float,int) and isfinite(x)


_FIELDS = {"name","at","axis","pixels","shift","depends","source"}


def _names(items):
    if (not isinstance(items,(list,tuple)) or any(not isinstance(k,str) or not k for k in items)
            or len(set(items))!=len(items)):
        raise ValueError("expected distinct nonempty labels")
    return tuple(items)


class Window:
    """A conjunction of translated observations, shared by all candidate rows."""

    def __init__(self, reads, *, margin=.001, changed=(), omit=()):
        if not _number(margin) or not 0<=margin<.5:
            raise ValueError("expected a margin in [0, .5)")
        if not isinstance(reads,(list,tuple)) or not reads:
            raise ValueError("expected a nonempty list of reads")
        changed, omit = _names(changed), _names(omit)
        self.margin = margin
        self.omit = omit
        self.pending = {}
        self.bounds = {k:dict(low=None,high=None,lower=[],upper=[]) for k in "xy"}
        self.active = []
        seen, dependencies = set(), set()
        withdrawn, used, open_ended = {}, set(), []
        last = 0
        for r in reads:
            if not isinstance(r,dict) or not _FIELDS<=set(r)<=_FIELDS|{"provides"}:
                raise ValueError("need name, at, axis, pixels, shift, depends and source; provides is optional")
            name, axis, shift, at = (r[k] for k in ("name","axis","shift","at"))
            if (not isinstance(name,str) or not name or name in seen or axis not in ("x","y")
                    or type(at) is not int or at<max(last,1) or (shift is not None and not _number(shift))
                    or not isinstance(r["source"],str) or not r["source"]):
                raise ValueError("use unique named, sourced reads in input order")
            seen.add(name)
            last = at
            pixels = r["pixels"]
            if (not isinstance(pixels,(list,tuple)) or len(pixels)!=2 or
                    any(p is not None and type(p) is not int for p in pixels)):
                raise ValueError("expected two integer pixel limits or null")
            a,b = pixels
            if (a is None and b is None) or (a is not None and b is not None and a>b):
                raise ValueError("missing or reversed pixel limits")
            needs = _names(r["depends"])
            dependencies.update(needs)
            gives = _names(r.get("provides",()))
            if name in omit:
                if gives or "provides" not in r:
                    open_ended.append((name,gives,len(self.active)))
                for k in gives:
                    withdrawn.setdefault(k,[]).append(name)
                continue
            stale = sorted(set(changed).intersection(needs))
            lost = {k:withdrawn[k] for k in needs if k in withdrawn}
            used.update(lost)
            if shift is None or stale or lost:
                self.pending[name] = dict(changed=stale, missing=shift is None)
                if lost:
                    self.pending[name]["withdrawn"] = lost
                self.active.append((name,axis,None,None))
                continue
            low = a-.5-shift if a is not None else None
            high = b+.5-shift if b is not None else None
            self.active.append((name,axis,low,high))
            limits = self.bounds[axis]
            for side,edge,value in (("low","lower",low),("high","upper",high)):
                if value is None:
                    continue
                old = limits[side]
                if old is None or (value>old if side=="low" else value<old):
                    limits[side],limits[edge] = value,[name]
                elif value==old:
                    limits[edge].append(name)
        if not self.active or set(changed)-dependencies or set(omit)-seen:
            raise ValueError("unknown dependency, unknown read or no active reads")
        # No warning when nothing later remains to rely on the omitted read.
        self.unlinked = [k for k,gives,before in open_ended
                         if before<len(self.active) and not used.intersection(gives)]

    def check(self, x, y):
        """Keep both coordinates from one candidate; report ties and stale reads."""
        if any(v is not None and not _number(v) for v in (x,y)):
            raise ValueError("expected a finite coordinate or null")
        outside, unknown = [], []
        for name,axis,lo,hi in self.active:
            p = x if axis=="x" else y
            if name in self.pending or p is None:
                unknown.append(name)
                continue
            distance = min(p-lo if lo is not None else float("inf"),
                           hi-p if hi is not None else float("inf"))
            if distance < -self.margin:
                outside.append(name)
            elif distance <= self.margin:
                unknown.append(name)
        return dict(status="outside" if outside else "unknown" if unknown else "inside",
                    outside=outside, unknown=unknown)


def query(arg):
    """JSON interface. Bounds describe known reads only, not verified game limits."""
    if not isinstance(arg,dict) or set(arg)-{"reads","margin","changed","omit","points"}:
        raise ValueError("unexpected read-window option")
    w = Window(arg["reads"],margin=arg.get("margin",.001),changed=arg.get("changed",()),omit=arg.get("omit",()))
    points = arg.get("points",{})
    if not isinstance(points,dict):
        raise ValueError("expected named points")
    results = {}
    for label,p in points.items():
        if not isinstance(label,str) or not label or not isinstance(p,(tuple,list)) or len(p)!=2:
            raise ValueError("use named [x,y] pairs")
        results[label] = w.check(*p)
    return dict(bounds=w.bounds, pending=w.pending, omitted=list(w.omit), unlinked=w.unlinked,
                margin=w.margin, points=results,
                note="Only known displacements constrain these open bounds. Ties and changed reads require replay.")
