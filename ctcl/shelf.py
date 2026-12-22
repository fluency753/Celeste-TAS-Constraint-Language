"""Propose horizontal reads at static tops. Contact hypotheses, not a simulator."""
from math import isfinite

from .crossing import Platform
from .read_window import query
from .surfaces import exposed_tops
from .translate import Observation


def _position(item, frame):
    if item is None:
        return None
    if not isinstance(item,dict):
        raise ValueError("expected a position record or null")
    if any(item.get(k) is None for k in ("x","y","movementCounter")):
        return None
    x,y = item["x"],item["y"]
    c = item["movementCounter"]
    if (type(x) is not int or type(y) is not int or not isinstance(c,(tuple,list)) or len(c)!=2
            or any(type(v) not in (float,int) or not -.5<=v<=.5 for v in c)
            or abs(x+c[0]-frame.x)>.01 or abs(y+c[1]-frame.y)>.01):
        raise ValueError("expected aligned integer positions and residuals")
    return x,y,x+c[0]


def _side(platform, x):
    if platform.overlaps(x):
        return "overlap", [platform.left-3,platform.right+3]
    if x<=platform.left-4:
        return "left", [None,platform.left-4]
    return "right", [platform.right+4,None]


def _read(kind, p, index, sample, frame, phase, event):
    x,_,continuous = sample
    side,band = _side(p,x)
    lo,hi = band
    return dict(name=f"{kind}:{p.label}:{index}:{phase}",at=index,tick=frame.tick,
                kind=kind,label=p.label,top=p.top,side=side,phase=phase,event=event,
                x=continuous,pixel=x,pixels=band,ground=frame.ground,
                left_slack=None if lo is None else continuous-(lo-.5),
                right_slack=None if hi is None else hi+.5-continuous)


def scan(frames, fields, surfaces, radius=12):
    """All reads are after the indexed input. 'before' reads use the previous index."""
    if type(radius) is not int or radius<0 or not frames or len(fields)!=len(frames):
        raise ValueError("need an integer radius and one position per input")
    samples = [_position(it,f) for it,f in zip(fields,frames)]
    surfaces = tuple(surfaces)
    if len({(kind,p.label) for kind,p in surfaces})!=len(surfaces):
        raise ValueError("use unique surface labels per kind")
    missing, events = [], []
    for j in range(1,len(frames)):
        before, after = samples[j-1:j+1]
        if before is None or after is None:
            missing.append(j+1)
            continue
        _,y0,u = before
        x,y,v = after
        for kind,p in surfaces:
            if y0>p.top or y<p.top:
                continue
            if y==p.top and frames[j-1].vy>0 and frames[j].vy==0 and p.overlaps(x):
                event = "touch"
            elif (y>p.top and not p.overlaps(x)
                  and min(abs(z-edge) for z in (u,v) for edge in (p.left,p.right))<=radius):
                event = "pass"
            else:
                continue
            if y0==p.top:
                events.append(_read(kind,p,j,before,frames[j-1],"before",event))
            events.append(_read(kind,p,j+1,after,frames[j],"after",event))
    # Simultaneous surfaces can otherwise interleave before/after reads.
    events.sort(key=lambda r:r["at"])
    return dict(reads=events,missing=missing,inputs=len(frames))


def bind(sheet, start, x, *, until=None, stale_from=None):
    """Make a working copy for a continuous X at the end of input start."""
    end = sheet["inputs"] if until is None else until
    if (type(start) is not int or type(end) is not int or not 0<=start<end<=sheet["inputs"]
            or type(x) not in (float,int) or not isfinite(x)):
        raise ValueError("use an ordered range and a measured reference X")
    if stale_from is not None and (type(stale_from) is not int or not start<stale_from<=end):
        raise ValueError("change point must follow the reference and be in range")
    return [dict(name=r["name"],at=r["at"],axis="x",pixels=r["pixels"],
                 shift=None if stale_from is not None and r["at"]>=stale_from else r["x"]-x,
                 depends=["horizontal_displacement"],
                 source=f"{r['event']} {r['side']} at tick {r['tick']}; conditional reference displacement")
            for r in sheet["reads"] if start<r["at"]<=end]


def inspect(arg):
    """Read an outline-compatible trace. Include static surfaces only."""
    frames = [Observation(**f) for f in arg["frames"]]
    if not frames or any(f.tick-(frames[i-1].tick if i else 0) not in (0,1) for i,f in enumerate(frames)):
        raise ValueError("expected contiguous input clocks")
    terrain, platforms = arg.get("terrain"),arg.get("platforms")
    surfaces = []
    if terrain is not None:
        surfaces.extend(("solid",p) for p in exposed_tops(**terrain))
    if platforms is not None:
        surfaces.extend(("one_way",Platform(**p)) for p in platforms)
    fields = arg.get("fields")
    if fields is None:
        fields = [None]*len(frames)
    if not isinstance(fields,(list,tuple)):
        raise ValueError("expected a list of integer positions")
    sheet = scan(frames,fields,surfaces,arg.get("radius",12))
    sheet.update(terrain=terrain is not None, platforms=platforms is not None)
    return sheet


def workspace(arg):
    """Choose the origin and optional overrides outside the original observations."""
    sheet = inspect(arg["record"])
    start = arg["start"]
    if type(start) is not int or not 1<=start<sheet["inputs"]:
        raise ValueError("choose a post-input origin before the end")
    x = arg["record"]["frames"][start-1]["x"]
    reads = bind(sheet,start,x,until=arg.get("until"),stale_from=arg.get("stale_from"))
    omit = arg.get("omit",[])
    if not reads and omit:
        raise ValueError("no reads to omit")
    result = query(dict(reads=reads,omit=omit,points=arg.get("points",{"original":[x,None]}),
                        margin=arg.get("margin",.001))) if reads else None
    return dict(observations=sheet, start=start, x=x, reads=reads, window=result,
                note="Observed sides only. No reads means no estimate. Contact, vertical timing, world and outcome require replay.")
