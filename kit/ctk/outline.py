"""Summarize a single digital visit. The output is a draft, not a route constraint."""
from collections import Counter
from dataclasses import asdict
from math import isfinite

from .core.crossing import Platform, crossings
from .core.surfaces import descent_checks, exposed_tops
from .core.translate import Observation, draft


def _control(row):
    fields = ("forceMoveXTimer", "wallBoostTimer")
    if not isinstance(row, dict) or any(type(row.get(k)) not in (int, float) or not isfinite(row[k]) for k in fields):
        return None
    return row["forceMoveXTimer"], row["wallBoostTimer"]


def _risks(rows, first, last):
    affected = {"forced": [], "boost": [], "unknown": []}
    for i in range(first, last+1):
        before = _control(rows[i-2]) if i > 1 else None
        after = _control(rows[i-1])
        if before is None or after is None:
            affected["unknown"].append(i)
            continue
        if before[0] > 0:
            affected["forced"].append(i)
        if before[1] > 0 or after[1] > 0:
            affected["boost"].append(i)
    return affected


def _position(row, frame):
    if not isinstance(row, dict) or any(k not in row for k in ("x", "y", "movementCounter")):
        return None
    x, y = row["x"], row["y"]
    counters = row["movementCounter"]
    if (type(x) is not int or type(y) is not int or not isinstance(counters, (list, tuple))
            or len(counters)!=2 or any(type(c) not in (float, int) or not -.5 <= c <= .5 for c in counters)):
        raise ValueError("整数位置与两个半像素内余量必须分开记录")
    if abs(x+counters[0]-frame.x) > .01 or abs(y+counters[1]-frame.y) > .01:
        raise ValueError("轨迹与位置字段没有对齐")
    return x, counters[0], y, frame.ground


def outline(arg):
    keys = arg["inputs"]
    frames = [Observation(**row) for row in arg["frames"]]
    entry = Observation(**arg["entry"]) if arg.get("entry") is not None else None
    result = draft(keys, frames, entry)
    fields = arg.get("fields")
    if fields is not None and (not isinstance(fields, list) or len(fields)!=len(frames)):
        raise ValueError("额外字段需要逐输入对齐")
    platforms = arg.get("platforms")
    if platforms is not None:
        platforms = tuple(Platform(**row) for row in platforms)
    terrain = arg.get("terrain")
    surfaces = [("one_way", p) for p in platforms or ()]
    if terrain is not None:
        surfaces.extend(("solid", p) for p in exposed_tops(**terrain))
    assumed = arg.get("assumed_tops")
    if assumed is not None:
        if not isinstance(assumed, list):
            raise ValueError("实体顶面需要一个列表")
        surfaces.extend(("assumed", Platform(**row)) for row in assumed)
    positions = None
    if fields is not None:
        positions = [_position(f, obs) for f, obs in zip(fields, frames)]
    result["descent"] = None
    if positions is not None and any(v is not None for v in (terrain, platforms, assumed)):
        result["descent"] = descent_checks(positions, surfaces)
        result["descent"].update(has_tiles=terrain is not None, has_one_way=platforms is not None,
                                 has_assumed=assumed is not None)
    coverage = Counter()
    for row in result["segments"]:
        start, end = row["first"], row["last"]
        coverage[row["kind"]] += end-start+1
        if not row["direction"]:
            continue
        row["controls"] = _risks(fields, start, end) if fields is not None else None
        row["crossings"] = None
        if fields is not None and platforms is not None and start > 1:
            samples = positions[start-2:end]
            if None not in samples:
                row["crossings"] = [dict(asdict(hit), input=start+hit.step-1)
                                    for hit in crossings(platforms, samples)]
    result["coverage"] = dict(coverage)
    result["note"] = ("按键变化不等于动作。air_x 只表示原轨迹符合普通高速横移；"
                      "强制方向、墙面增速窗口和中途越台须另验。null 表示缺观测，不是没有风险。")
    return result
