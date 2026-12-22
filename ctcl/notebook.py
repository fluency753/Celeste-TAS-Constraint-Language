"""A read-only visit page, a separate question and an optional replay audit."""
from hashlib import sha256
import json

from .shelf import _position, bind, inspect
from .read_window import query as invert
from .translate import Observation, draft


def _identity(record):
    if not isinstance(record,dict):
        raise ValueError("expected a labelled record")
    for field in ("visit","revision","sampling"):
        if not isinstance(record.get(field),str) or not record[field]:
            raise ValueError("label the visit, revision and sampling convention")
    if type(record.get("start")) is not int or record["start"]<0:
        raise ValueError("provide the chapter clock immediately before this visit")
    return {k:record[k] for k in ("visit","revision","sampling","start")}


def _frames(record):
    try:
        return [Observation(**r) for r in record["frames"]]
    except TypeError as exc:
        raise ValueError("incomplete observation") from exc


def _page(record):
    identity = _identity(record)
    allowed = {"inputs","entry","frames","fields","terrain","platforms","radius",*identity}
    if set(record)-allowed:
        raise ValueError("unexpected field in original record")
    if (not isinstance(record["inputs"],(list,tuple)) or not isinstance(record["frames"],(list,tuple))
            or not record["frames"]):
        raise ValueError("expected an array of digital inputs and post-input frames")
    frames = _frames(record)
    entry = Observation(**record["entry"]) if record.get("entry") is not None else None
    facts = draft(record["inputs"],frames,entry)
    sheet = inspect(record)
    source = sha256(json.dumps(record,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    spans = [{k:s[k] for k in ("first","last","kind","direction","releases","next_event")}
             for s in facts["segments"]]
    for event in facts["events"]:
        f = frames[event["i"]-1]
        event.update(x=f.x, y=f.y, vx=f.vx, vy=f.vy)
    return dict(version=1,source=source,**identity,spans=spans,events=facts["events"],
                key_changes=facts["key_changes"],**sheet)


def _text(page):
    lines = [f"{page['visit']} / {page['revision']} / {page['sampling']}",
             f"起始章时 {page['start']}，{page['inputs']} 输入，{len(page['missing'])} 对位置缺测",
             "静态台面观测，不是必要条件。动态对象和隐藏状态未知。",
             f"实心网格={page['terrain']} 单向台清单={page['platforms']}",
             "变化后：状态 / 接地 / 余冲 / X Y / VX VY"]
    for event in page["events"]:
        state,ground,stock = event["after"]
        lines.append(f"i{event['i']} t{event['tick']} {state} / {int(ground)} / {stock} / "
                     f"{event['x']:.4f} {event['y']:.4f} / {event['vx']:.4f} {event['vy']:.4f}")
    lines.append("台顶读数：位置对应本输入末，before 是下一输入的步前值")
    for r in page["reads"]:
        a,b = r["pixels"]
        band = f"{a if a is not None else '*'}..{b if b is not None else '*'}"
        lines.append(f"i{r['at']} t{r['tick']} {r['name']} {r['event']} {r['side']} "
                     f"顶面={r['top']} X={r['x']:.4f} 整数={r['pixel']} 同侧范围={band}")
    return "\n".join(lines)


def _geometry(result):
    """An open interval describes continuous coordinates, not attainable starts."""
    conflicts = {}
    marginal = []
    for axis, band in result["bounds"].items():
        if band["low"] is None or band["high"] is None:
            continue
        gap = band["low"] - band["high"]
        if gap > 2*result["margin"]:
            conflicts[axis] = dict(gap=gap, lower=band["lower"], upper=band["upper"])
        elif gap >= -2*result["margin"]:
            marginal.append(axis)
    status = "conflict" if conflicts else "unknown" if marginal or result["pending"] else "open"
    return dict(status=status, conflicts=conflicts, marginal=marginal)


def explain(arg):
    """Enrich a question with numeric gaps and single-read relaxations."""
    result = invert(arg)
    shape = _geometry(result)
    result["geometry"] = shape
    relax = {}
    # With tied extremal reads, releasing just one of the ties cannot help.
    for conflict in shape["conflicts"].values():
        for names in (conflict["lower"],conflict["upper"]):
            if len(names)==1:
                name, = names
                alternate = invert(dict(arg,omit=result["omitted"]+[name],points={}))
                relax[name] = _geometry(alternate)["status"]
    result["release_one"] = relax
    for name, row in result["points"].items():
        row["slack"] = {}
        for axis,p in zip("xy",arg["points"][name]):
            if p is None:
                continue
            lo,hi = (result["bounds"][axis][k] for k in ("low","high"))
            row["slack"][axis] = [None if lo is None else p-lo, None if hi is None else hi-p]
    return result


def _work(page, record, ask):
    if not isinstance(ask,dict) or set(ask)-{"start","until","stale_from","omit","points","margin","source","goals"}:
        raise ValueError("unexpected working option")
    at = ask["start"]
    if type(at) is not int or not 1<=at<page["inputs"]:
        raise ValueError("choose an observed origin before the end")
    x = record["frames"][at-1]["x"]
    gates = bind(page,at,x,until=ask.get("until"),stale_from=ask.get("stale_from"))
    end = ask["until"] if ask.get("until") is not None else page["inputs"]
    goals = ask.get("goals",[])
    if not isinstance(goals,(tuple,list)):
        raise ValueError("expected a list of optional horizontal goals")
    for goal in goals:
        if not isinstance(goal,dict) or set(goal)!={"name","at","pixels"}:
            raise ValueError("each horizontal goal needs name, at and pixels")
        i = goal["at"]
        if type(i) is not int or not at<i<=end:
            raise ValueError("goal outside the working range")
        if not isinstance(goal["name"],str) or not goal["name"]:
            raise ValueError("expected a named goal")
        stale = ask.get("stale_from")
        delta = None if stale is not None and i>=stale else record["frames"][i-1]["x"]-x
        gates.append(dict(goal,axis="x",shift=delta,depends=["horizontal_displacement"],
                          source="Author goal; conditional original displacement"))
    gates.sort(key=lambda g:g["at"])
    if "source" in ask and ask["source"]!=page["source"]:
        raise ValueError("working question was bound to another source")
    omit = ask.get("omit",[])
    if not isinstance(omit,(tuple,list)) or not all(isinstance(k,str) for k in omit):
        raise ValueError("omit expects names")
    available = {r["name"] for r in gates}
    if len(available)!=len(gates):
        raise ValueError("duplicate goal or conflicting read name")
    if not set(omit)<=available or len(set(omit))!=len(omit):
        raise ValueError("unknown or repeated omission")
    model = None
    if available-set(omit):
        model = explain(dict(reads=gates, omit=omit, points=ask.get("points",{"original":[x,None]}),
                             margin=ask.get("margin",.001)))
    return dict(source=page["source"],start=at,until=end,x=x,reads=gates,omitted=list(omit),window=model,
                missing=[i for i in page["missing"] if at<i<=end],
                scope="Same input indices, fixed horizontal shifts only. No window means no estimate.")


def _audit(page, original, work, trial):
    """Never copy the old result. Separate a displacement miss from a changed side."""
    identity = _identity(trial)
    if set(trial)-{"frames","fields",*identity}:
        raise ValueError("only supply trial identity and measured frames and fields")
    if any(page[k]!=identity[k] for k in ("visit","sampling")):
        raise ValueError("provide the same logical visit and sampling convention")
    frames = _frames(trial)
    if len(frames)>page["inputs"]:
        raise ValueError("compare only the shared fixed-length plan")
    fields = trial.get("fields")
    if fields is None:
        fields = [None]*len(frames)
    if not isinstance(fields,(list,tuple)) or len(fields)!=len(frames):
        raise ValueError("align the trial fields to its frames")
    samples = []
    tick = 0
    for f,extra in zip(frames,fields):
        if f.tick-tick not in (0,1):
            raise ValueError("noncontiguous trial clocks")
        tick = f.tick
        samples.append(_position(extra,f))
    at = work["start"]
    origin = frames[at-1].x if len(frames)>=at else None
    decisions = []
    for gate in work["reads"]:
        j = gate["at"]-1
        if gate["name"] in work["omitted"]:
            continue
        item = dict(name=gate["name"],at=j+1,side=None,shift_error=None,changed=None)
        if j<len(frames):
            actual = frames[j]
            before = original["frames"][j]
            item["changed"] = [k for k in ("tick","state","ground","dashes") if before[k]!=getattr(actual,k)]
            item["changed"] += [k for k in ("y","vy","vx") if abs(before[k]-getattr(actual,k))>.01]
            if gate["shift"] is not None:
                item["shift_error"] = actual.x-origin-gate["shift"]
            if samples[j] is not None:
                lo,hi = gate["pixels"]
                x = samples[j][0]
                item.update(pixel=x,side=(lo is None or lo<=x) and (hi is None or x<=hi))
        decisions.append(item)
    def first(test):
        return next((r["at"] for r in decisions if test(r)),None)
    return dict(**identity,observed=len(frames),x=origin,checks=decisions,
                first_shift_error=first(lambda r:r["shift_error"] is not None and abs(r["shift_error"])>.01),
                first_side_change=first(lambda r:r["side"] is False),
                first_other_change=first(lambda r:bool(r["changed"])),
                first_unknown=first(lambda r:r["side"] is None or r["shift_error"] is None),
                scope="First observed differences at selected reads only; no inferred outcome or cause.")


def query(arg):
    """D0 never sees the question. Passing a trial compares fixed input indices."""
    if not isinstance(arg,dict) or set(arg)-{"record","ask","trial","view"}:
        raise ValueError("unexpected notebook option")
    original = arg["record"]
    page = _page(original)
    view = arg.get("view","data")
    if view not in ("text","data","both"):
        raise ValueError("view must be text, data or both")
    out = dict(source=page["source"])
    if view!="text":
        out["page"] = page
    if view!="data":
        out["text"] = _text(page)
    if "ask" in arg:
        out["work"] = _work(page,original,arg["ask"])
    if "trial" in arg:
        if "ask" not in arg:
            raise ValueError("select a working question before comparing")
        out["audit"] = _audit(page,original,out["work"],arg["trial"])
    return out
