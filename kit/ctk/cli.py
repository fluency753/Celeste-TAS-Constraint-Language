"""查询命令。输入输出都是 JSON；不写文件，不联网，不调用模拟器。"""

import json
import os
import sys
from fractions import Fraction

from . import air, trace
from .core.milestones import query as milestones
from .core.notebook import query as notebook
from .core.read_window import query as read_window
from .outline import outline

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

AIR_NOTE = ("普通空中、无接触和风、不按下。持跳位只影响纵向更新；不模拟起跳、缓冲或换键。"
            "trace-check 只核对给定记录，不能证明其他按法满足前提。每条候选要再模拟。")


def _compress(frames):
    out = []
    for keys in frames:
        if out and out[-1][1] == keys:
            out[-1][0] += 1
        else:
            out.append([1, keys])
    return [f"{n},{k}" if k else str(n) for n, k in out]


def _expand(plan):
    out = []
    for item in plan:
        head, _, keys = str(item).partition(",")
        out += [keys] * int(head)
    return out


def _keys(move, held):
    return ",".join(k for k in ("R" if move > 0 else "L" if move < 0 else "", "J" if held else "") if k)


def cmd_formulas(arg):
    with open(os.path.join(ROOT, "formulas.json"), encoding="utf-8") as f:
        data = json.load(f)
    name = arg.get("name") if isinstance(arg, dict) else None
    if not name:
        return {"formulas": [{"id": x["id"], "title": x["title"], "status": x["status"]} for x in data["formulas"]],
                "how": "加 {\"name\": \"<id>\"} 看某一条的适用条件、已知对不上的情形和错的方向。完整内容在 FORMULAS.md。"}
    for x in data["formulas"]:
        if x["id"] == name:
            return x
    raise ValueError(f"没有这条公式：{name}")


def cmd_air_run(arg):
    plan = [trace.parse_keys(k)[:2] for k in _expand(arg["plan"])]
    rows = air.run(arg["start"], plan)
    for i, (row, keys) in enumerate(zip(rows, _expand(arg["plan"])), 1):
        row.update(frame=i, keys=keys)
    return {"rows": rows, "note": AIR_NOTE}


def cmd_air_reach(arg):
    start, xs, ys = arg["start"], arg.get("x") or {}, arg.get("y") or {}
    if ("py" in start) != ("vy" in start) or (ys and "py" not in start):
        raise ValueError("纵向约束需要起点 py 和 vy；只查横向时同时省略 py、vy 和 y")
    span = arg["frames"]
    lo, hi = (span, span) if isinstance(span, int) else span
    if type(lo) is not int or type(hi) is not int or not 1 <= lo <= hi <= 120:
        raise ValueError("frames 要在 1 到 120 之间")
    samples, out, earliest = int(arg.get("samples", 3)), {}, None
    if samples < 0:
        raise ValueError("samples 不能为负")
    missing = []
    for n in range(lo, hi + 1):
        item = {}
        try:
            rx, lx, hx = air.reach_x(start, n, xs)
            ry, ly, hy = air.reach_y(start, n, ys) if "py" in start else ({"feasible": True, "states": 1, "plans": 1, "skipped": "没给纵向起点"}, None, {})
        except air.TooMany as e:
            out[str(n)] = {"incomplete": str(e), "note": "没有算完，不能当作不可达。缩小 final 区间或加 path 的界再试。"}
            missing.append(n)
            continue
        item["x"], item["y"] = rx, ry
        item["joint_states"] = rx["states"] * ry["states"]
        item["joint_plans"] = rx["plans"] * ry["plans"]
        if item["joint_states"] and earliest is None:
            earliest = n
        if item["joint_states"] and samples:
            xplans = [air.backtrack(lx, s) for s in sorted(hx)[:samples]]
            yplans = [air.backtrack(ly, s) for s in sorted(hy)[:samples]] if ly else [[0] * n]
            from itertools import islice, product
            item["samples"] = [_compress([_keys(m, h) for m, h in zip(xp, yp)])
                               for xp, yp in islice(product(xplans, yplans), samples)]
        out[str(n)] = item
    unknown = bool(missing) and (earliest is None or missing[0] < earliest)
    status = "unknown" if unknown else "found" if earliest is not None else "empty"
    return {"status": status, "earliest": None if unknown else earliest, "first_found": earliest,
            "incomplete_frames": missing, "by_frames": out, "note": AIR_NOTE,
            "reading": {"unknown": "更早或全部时限未算完。first_found 只是已找到的时刻，不能认定最早或无解。",
                        "found": "earliest 是所查模型和时限内的最早命中；其他未完成的时限仍然未知。",
                        "empty": "所查模型区间内未命中，不代表真实路线无解。"}[status]}


def cmd_trace_check(arg):
    return trace.check(arg["start"], arg["frames"], float(arg.get("tol", 0.0)))


def cmd_worksheet(arg):
    from .core.worksheet import query
    return dict(query(arg), note="只检查给出的关系。区间为整数闭区间；partial 含未核对分支。"
                "issues 按条件顺序列出，若首项未知，不能把后面的冲突认作首因。变更后应回放。")


def _frac(v):
    return v if isinstance(v, int) else Fraction(str(v)) if isinstance(v, str) else Fraction(v)


def cmd_landing(arg):
    from itertools import product

    from .core.landing import Fall, Landing
    from .core.moments import Flight

    fl, fa, pl = arg["flight"], arg["fall"], arg["platform"]
    steps = int(fl["steps"])
    flight = Flight(_frac(fl["x"]), _frac(fl["vx"]), steps, tuple(range(steps)))
    fall = Fall(int(fa["y"]), float(fa.get("counter", 0.0)), float(fa["vy"]), float(fa.get("timer", 0.0)),
                float(fa.get("jump_speed", 0.0)), bool(fa.get("auto", False)))
    envelope = arg.get("envelope", "outer")
    query = Landing(flight, fall, int(pl["left"]), int(pl["right"]), int(pl["top"]), envelope, _frac(arg.get("drift", 0)))
    if "holds" not in arg and steps > 16:
        return {"status": "unknown", "count": None, "incomplete": "持跳全枚举超过 16 步，请显式给出 holds 或拆段。"}
    holds = [tuple(h) for h in arg["holds"]] if "holds" in arg else list(product((0, 1), repeat=steps))
    floor = arg.get("min_speed")
    result = query.solve(holds, None if floor is None else _frac(floor))
    shown = []
    for held, released in result.patterns():
        if len(shown) >= int(arg.get("samples", 5)):
            break
        shown.append({"jump_held": list(held), "release_forward": list(released)})
    return {"envelope": envelope, "count": result.count, "nearest_entry_shift": result.shift, "samples": shown,
            "reading": "count 是模型内末步落台的按法数。outer 和 inner 只按抽样偏差调整判定线；"
                       "不能据此硬排除或确认实际按法，尤其是新接触、改变跳键和末速下限。"
                       "nearest_entry_shift 是让模型有解的最小入口整像素平移（横, 纵），为 null 不代表游戏里无解。",
            "note": "坐标要先变成前进方向为正：向左飞时把所有横坐标取负，台面 [left, right) 变成 [-right, -left)。"
                    "只核对过静止的实心台面。前提见 formulas 的 landing。"}


def cmd_zip(arg):
    from .core.zip_phase import Rider, Zip

    b = arg["block"]
    block = Zip(int(b["x"]), int(b["y"]), int(b["width"]), int(b["height"]), int(b["target_x"]), int(b["target_y"]))
    out = {"track": [list(block.track(age)) for age in range(38)]}
    pixels = int(arg.get("pixels", 1))
    out["first_moved"] = next((age for age in range(38)
                               if max(abs(block.track(age)[0] - block.x), abs(block.track(age)[1] - block.y)) >= pixels), None)
    if arg.get("riders"):
        hit = None
        for update, r in enumerate(arg["riders"], 1):
            if block.touches(Rider(int(r["x"]), int(r["y"]), int(r.get("height", 11)), int(r.get("side", 0)))):
                hit = update
                break
        out["triggered_at_update"] = hit
    out["reading"] = ("track[age] 是触发后第 age 次机关更新结束时块的整数位置，age 0 到 7 不动，37 到达。"
                      "只数机关真的更新了的帧，冻结帧不算。first_moved 是离开原位至少 pixels 像素的最早 age。"
                      "triggered_at_update 是 riders 里第几项最先碰到（从 1 数）；为 null 只表示给的这些帧里没碰到。")
    return out


def cmd_bounce(arg):
    from .core.bounce_block import Block

    b, t = arg["block"], arg["touch"]
    block = Block(int(b["x"]), int(b["y"]), int(b["width"]), int(b["height"]))
    px, py, height = int(t["px"]), int(t["py"]), int(t.get("height", 11))
    touched = block.touched_from_top(px, py, float(t.get("vy", 0.0)))
    out = {"touched": touched}
    if touched or arg.get("force"):
        bounce = block.bounce(px, py, height)
        out["dir"] = list(bounce.dir)
        out["timeline"] = [{"age": a, "pos": list(bounce.position(a)), "lift": list(bounce.lift(a))}
                           for a in range(bounce.last_age + 1)]
        out["windup_updates"], out["full_lift_from"], out["last_age"] = bounce.WINDUP_UPDATES, bounce.full_lift_from, bounce.last_age
    out["reading"] = ("touched：这一帧玩家更新后的碰撞箱算不算踩到（脚底等于块顶、左右搭上至少 1 像素、没有在上升）。"
                      "age 是踩到之后块的第几次更新（踩到的那次是 0，冻结帧不算）。lift 是那次更新之后站在块上起跳能拿到的借速。"
                      "弹出期间某次更新时块上没人，弹出就在那次更新后结束。前提：蓄力期间人不在块上走动。")
    return out


def cmd_selftest(arg):
    with open(os.path.join(ROOT, "selftest.json"), encoding="utf-8") as f:
        cases = json.load(f)
    bad = []
    for case in cases:
        got = json.loads(json.dumps(COMMANDS[case["cmd"]](case["arg"]), ensure_ascii=False, default=str))
        if got != case["expect"]:
            bad.append(case["name"])
    return {"cases": len(cases), "failed": bad,
            "note": "只检查这台机器上算出来的和打包时一样（浮点行为一致），不代表又对了一遍模拟器。"}


COMMANDS = {"formulas": cmd_formulas, "air-run": cmd_air_run, "air-reach": cmd_air_reach, "trace-check": cmd_trace_check,
            "worksheet": cmd_worksheet, "outline": outline, "milestones": milestones,
            "notebook": notebook, "read-window": read_window,
            "landing": cmd_landing, "zip": cmd_zip, "bounce": cmd_bounce, "selftest": cmd_selftest}


def _show(result):
    """顶层每个键占一行，里面不再换行：人能扫读，也省字数。"""
    if not isinstance(result, dict):
        return json.dumps(result, ensure_ascii=False, default=str)
    rows = [f" {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False, default=str)}" for k, v in result.items()]
    return "{\n" + ",\n".join(rows) + "\n}"


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help") or argv[0] not in COMMANDS:
        print("用法：python3 run.py <命令> ['<JSON>' | @文件 | -]\n命令：" + "、".join(COMMANDS)
              + "\n说明见 README.md，例子在 examples/。", file=sys.stderr)
        return 0 if argv and argv[0] in ("-h", "--help", "help") else 2
    raw = argv[1] if len(argv) > 1 else "{}"
    if raw == "-":
        raw = sys.stdin.read()
    elif raw.startswith("@"):
        with open(raw[1:], encoding="utf-8") as f:
            raw = f.read()
    try:
        result = COMMANDS[argv[0]](json.loads(raw))
    except (ValueError, KeyError, TypeError) as e:
        print(json.dumps({"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
        return 1
    print(_show(result))
    return 0
