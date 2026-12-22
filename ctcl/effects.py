"""Read a fixed visit and ask which *measured* changes might offset a new entry.

No game physics or success labels. Traces end at the first exit or last live
input. The caller binds the same visit and sampling convention on both sides.
"""
from dataclasses import asdict
from hashlib import sha256
import json
from math import isfinite

from .translate import Observation, draft


TOL = .01
DISCRETE = ("tick", "state", "ground", "dashes")
MOTION = ("x", "y", "vx", "vy")


def _stamp(data):
    return sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _frames(rows):
    if not isinstance(rows, (tuple, list)):
        raise ValueError("expected a list of post-input readings")
    try:
        frames = tuple(Observation(**r) for r in rows)
    except TypeError as exc:
        raise ValueError("incomplete reading") from exc
    tick = 0
    for f in frames:
        if f.tick-tick not in (0, 1):
            raise ValueError("noncontiguous local clock")
        tick = f.tick
    return frames


def _visit(data, *, full):
    if not isinstance(data, dict) or set(data) != {"visit","revision","sampling","start","inputs","entry","frames"}:
        raise ValueError("provide visit, revision, sampling, start, inputs, entry, frames")
    if (not all(isinstance(data[k], str) and data[k] for k in ("visit","revision","sampling"))
            or type(data["start"]) is not int or data["start"] < 0):
        raise ValueError("name the recording and supply its chapter clock")
    entry, = _frames([data["entry"]])
    frames = _frames(data["frames"])
    keys = data["inputs"]
    if (entry.tick or not isinstance(keys, (tuple, list)) or not keys or len(frames)>len(keys)
            or any(not isinstance(k,str) or len(set(k))!=len(k) or set("LR")<=set(k)
                   or set("UD")<=set(k) for k in keys)
            or (full and len(frames)!=len(keys))):
        raise ValueError("use a zero-tick entry and a complete original visit")
    return entry, frames


def page(record):
    """Target-free, serializable facts from one visit, without alternate plays."""
    entry, frames = _visit(record, full=True)
    sheet = draft(record["inputs"], frames, entry)
    sheet.update(source=_stamp(record), visit=record["visit"], revision=record["revision"],
                 sampling=record["sampling"], start=record["start"])
    return sheet


def summary(sheet):
    """Short human view of page(), including every unmodelled span."""
    lines = [f"{sheet['visit']} / {sheet['revision']} / {sheet['sampling']}",
             f"start {sheet['start']} / {sheet['inputs']} inputs / source {sheet['source']}",
             "input | tick | state / ground / stock | X Y VX VY | observed branch"]
    for row in sheet["segments"]:
        end = row["after"]
        motion = " ".join(f"{end[k]:.4f}" for k in MOTION)
        label = row["kind"]
        if label=="air_x":
            label += f" dir={row['direction']} k={row['count']} w={row['weight']}"
        lines.append(f"{row['first']}..{row['last']} | {end['tick']} | "
                     f"{end['state']} / {int(end['ground'])} / {end['dashes']} | {motion} | {label}")
    lines.append("Post-input observations, not requirements. World and continuation unverified.")
    return "\n".join(lines)


def _different(a, b):
    return [k for k in DISCRETE if getattr(a,k) != getattr(b,k)] + [
        k for k in MOTION if abs(getattr(a,k)-getattr(b,k)) > TOL]


def _breaks(old, new):
    first = {}
    for i,(a,b) in enumerate(zip(old,new)):
        for field in _different(a,b):
            first.setdefault(field, i)
    return first


def _evidence(old, probe, i, at, extend):
    """Cut off at a *measured* branch change. Never extrapolate the new outcome."""
    if i > at:
        return dict(basis="after_read")
    last = min(len(probe),at)
    stop = []
    for j in range(i-1,last):
        stop = [k for k in _different(old[j],probe[j]) if k not in ("x","vx")]
        if stop:
            last = j
            break
    info = dict(through=last, stop=stop or (["truncated"] if last<at else []))
    if last<i:
        return dict(info,basis="unknown")
    dx = probe[last-1].x-old[last-1].x
    dv = probe[last-1].vx-old[last-1].vx
    if last==at:
        return dict(info,basis="observed",dx=dx,dvx=dv)
    if extend and last-i>=2:
        tail = range(last-3,last)
        offsets = [probe[j].x-old[j].x for j in tail]
        if max(offsets)-min(offsets)<=TOL and all(abs(probe[j].vx-old[j].vx)<=TOL for j in tail):
            return dict(info,basis="extrapolated",dx=dx,dvx=0.)
    return dict(info,basis="unknown")


def _inspect(reference, alternative):
    old_entry, old = _visit(reference, full=True)
    new_entry, new = _visit(alternative, full=False)
    if (reference["visit"]!=alternative["visit"] or reference["sampling"]!=alternative["sampling"]
            or tuple(reference["inputs"])!=tuple(alternative["inputs"])):
        raise ValueError("need the same visit, sampling and input plan")
    first = _breaks((old_entry,)+old, (new_entry,)+new)
    branch = min((first[k] for k in DISCRETE if k in first), default=None)
    return old,new,dict(first=first, branch=branch, observed=len(new),
                        start_delta=alternative["start"]-reference["start"],
                        world="unknown", outcome="replay", original=_stamp(reference),
                        replacement=_stamp(alternative))


def query(arg):
    """Rank horizontal probes without deleting failed, unknown or later choices.

    Each probe is one horizontal change from the original visit, recorded under
    that entry. The requested VX test concerns the added effect, not equality
    with the old route. All estimates on the new route require replay.
    """
    if not isinstance(arg,dict) or set(arg)-{"reference","replacement","probes","source","at","target_x","keep_vx","extend","limit"}:
        raise ValueError("unexpected effect query")
    ref = arg["reference"]
    old,new,report = _inspect(ref,arg["replacement"])
    branch = report["branch"]
    default = len(new) if branch is None else max(0,branch-1)
    at = arg.get("at",default)
    if type(at) is not int or not 0<=at<=len(new) or ("at" in arg and not at):
        raise ValueError("read a live post-input sample")
    target = arg.get("target_x",old[at-1].x if at else None)
    extend, keep = arg.get("extend",False),arg.get("keep_vx",False)
    probes = arg.get("probes",[])
    if not isinstance(probes,(list,tuple)):
        raise ValueError("expected a probe list")
    if (probes or "source" in arg) and arg.get("source")!=report["original"]:
        raise ValueError("bind the probe list to the original page source")
    limit = arg.get("limit",len(probes))
    if (type(extend) is not bool or type(keep) is not bool or type(limit) is not int or limit<0
            or ((at or target is not None) and (type(target) not in (int,float) or not isfinite(target)))):
        raise ValueError("invalid query options")
    delta = target-new[at-1].x if at else None
    report.update(at=at or None, target_x=target, needed_dx=delta, keep_vx=keep,
                  reference=asdict(old[at-1]) if at else None, current=asdict(new[at-1]) if at else None,
                  past_break=bool(branch is not None and at and at>=branch))
    rows = []
    seen = set()
    for probe in probes:
        if not isinstance(probe,dict) or set(probe)!={"i","move","frames"}:
            raise ValueError("a probe needs i, move and frames")
        i,m = probe["i"],probe["move"]
        if (type(i) is not int or not 1<=i<=len(old) or m not in ("L","","R") or (i,m) in seen
                or m=="".join(k for k in ref["inputs"][i-1] if k in "LR")):
            raise ValueError("expected a distinct single change of horizontal direction")
        seen.add((i,m))
        sample = _frames(probe["frames"])
        if not i-1<=len(sample)<=len(old) or sample[:i-1]!=old[:i-1]:
            raise ValueError("old probe prefix does not match the original")
        row = _evidence(old,sample,i,at,extend) if at else dict(basis="unknown")
        row.update(i=i,move=m,priority=False)
        if "dx" in row:
            row["residual"] = delta-row["dx"]
            row["same_vx"] = abs(row["dvx"])<=TOL
            row["priority"] = abs(row["residual"])<abs(delta) and (not keep or row["same_vx"])
        rows.append(row)
    # Stable input order breaks ties. Truncating a display never changes the counts.
    rows.sort(key=lambda r: (0,abs(r["residual"])) if r["priority"] else (1,0))
    report.update(total=len(rows),prioritized=sum(r["priority"] for r in rows),
                  omitted=max(0,len(rows)-limit), suggestions=rows[:limit])
    return report
