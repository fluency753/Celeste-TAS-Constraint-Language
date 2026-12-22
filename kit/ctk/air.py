"""空中段的穷举：只用核对过的逐帧规则，横向和纵向分开算。

前提（这一段的每一帧都要满足，否则结果不能信）：
- 普通状态，这一帧结束时在空中；玩家每帧都正常更新（没有冻结帧、暂停、慢动作）。
- 不碰任何东西：墙、地面、天花板、单向台、会动的块、弹簧等。
- 没有风；不在太空房间；没有拿着东西。
- 不按下（纵速可能到 160 时）；不贴墙下滑；不发生新的起跳。持跳位不模拟按键缓冲。
- 自动跳标记（auto_jump）在这一段里不变。

横向每帧三种选择：按左、不按、按右。纵向每帧两种选择：按着跳、没按着跳。两个轴互不影响，所以分开枚举，
合起来的状态数是两边的乘积。"穷举"指在上面的前提内把所有按法都算过。
"""

from .core.float32 import DT, f32
from .core.physics import air_step_x, air_step_y, move_axis

SLACK = 0.01          # 剪枝用的余量（像素），只会让剪枝更保守
MAX_STATES = 400_000  # 每一帧最多保留的不同状态数，超过就报"没算完"，不给结论


class TooMany(Exception):
    """状态太多，没有算完。这不是"不可达"。"""


def run(start, plan):
    """按给定按键逐帧算。plan 是 [(横向 -1/0/1, 是否按着跳), ...]。返回每帧结束时的状态表。"""
    px, cx, vx = int(start["px"]), f32(start.get("cx", 0.0)), f32(start["vx"])
    py, cy, vy = int(start["py"]), f32(start.get("cy", 0.0)), f32(start["vy"])
    timer, var_speed = f32(start.get("var_timer", 0.0)), f32(start.get("var_speed", 0.0))
    auto = bool(start.get("auto_jump", False))
    rows = []
    for move, held in plan:
        vx = air_step_x(vx, move)
        px, cx = move_axis(px, cx, vx)
        vy, timer = air_step_y(vy, bool(held), auto, timer, var_speed)
        py, cy = move_axis(py, cy, vy)
        rows.append({"px": px, "cx": cx, "vx": vx, "py": py, "cy": cy, "vy": vy, "var_timer": timer})
    return rows


_SPAN = {}


def _span(vx, frames):
    """从横速 vx 再走 frames 帧，位移最多和最少各是多少（一直按右、一直按左）。

    横速更新对"上一帧横速"单调不减，按右得到的横速不小于另外两种选择，所以一直按右就是最远。
    """
    key = (vx, frames)
    if key not in _SPAN:
        out = []
        for move in (1, -1):
            v, d = vx, 0.0
            for _ in range(frames):
                v = air_step_x(v, move)
                d += f32(v * DT)
            out.append(d)
        _SPAN[key] = tuple(out)
    return _SPAN[key]


def _band(pair):
    lo, hi = (pair or (None, None))
    return (float("-inf") if lo is None else lo), (float("inf") if hi is None else hi)


def layers_x(px, cx, vx, frames, moves=(-1, 0, 1), final=None, path=None, max_states=MAX_STATES):
    """横向逐帧展开。状态是 (整数位置, 余量, 横速)，完全相同的状态合并，并记下有多少种按法到达它。

    final=(lo, hi)：最后一帧整数位置要落在闭区间里（None 表示那一侧不限）。只用它来提前丢掉注定到不了的状态。
    path=(lo, hi)：中间每一帧整数位置都要在闭区间里，用来表达"不能越过这条线"。
    返回每一帧的 {状态: (上一帧状态, 这一帧的选择, 按法数)}。
    """
    f_lo, f_hi = _band(final)
    p_lo, p_hi = _band(path)
    layers = [{(int(px), f32(cx), f32(vx)): (None, None, 1)}]
    for i in range(1, frames + 1):
        rest, cur = frames - i, {}
        for st, (_, _, n) in layers[-1].items():
            p, c, v = st
            for m in moves:
                v2 = air_step_x(v, m)
                p2, c2 = move_axis(p, c, v2)
                if rest and not p_lo <= p2 <= p_hi:
                    continue
                far, near = _span(v2, rest)
                if p2 + c2 + far < f_lo - 0.5 - SLACK or p2 + c2 + near > f_hi + 0.5 + SLACK:
                    continue
                s2 = (p2, c2, v2)
                old = cur.get(s2)
                cur[s2] = (st, m, n) if old is None else (old[0], old[1], old[2] + n)
        if len(cur) > max_states:
            raise TooMany(f"横向第 {i} 帧有 {len(cur)} 个状态，超过上限 {max_states}")
        layers.append(cur)
    return layers


def layers_y(py, cy, vy, frames, var_timer=0.0, var_speed=0.0, auto_jump=False, path=None, max_states=MAX_STATES,
             initial_held=None):
    """纵向逐帧展开。状态是 (整数位置, 余量, 纵速, 可变跳计时)。path 同上，按脚底的整数位置算（向下为正）。"""
    p_lo, p_hi = _band(path)
    var_speed = f32(var_speed)
    if initial_held is not None and type(initial_held) is not bool:
        raise ValueError("initial_held 必须为布尔值；省略时持跳位可任意变化")
    # Under a no-repress constraint, whether the key is still held affects the
    # next move even when all physical fields match. Keep it until the last layer.
    initial = (int(py), f32(cy), f32(vy), f32(var_timer))
    if initial_held is not None:
        initial += (initial_held,)
    layers = [{initial: (None, None, 1)}]
    for i in range(1, frames + 1):
        rest, cur = frames - i, {}
        for st, (_, _, n) in layers[-1].items():
            p, c, v, t = st[:4]
            for held in ((0, 1) if initial_held is None or st[4] else (0,)):
                v2, t2 = air_step_y(v, bool(held), auto_jump, t, var_speed)
                p2, c2 = move_axis(p, c, v2)
                if rest and not p_lo <= p2 <= p_hi:
                    continue
                s2 = (p2, c2, v2, t2)
                if rest and initial_held is not None:
                    s2 += (held,)
                old = cur.get(s2)
                cur[s2] = (st, held, n) if old is None else (old[0], old[1], old[2] + n)
        if len(cur) > max_states:
            raise TooMany(f"纵向第 {i} 帧有 {len(cur)} 个状态，超过上限 {max_states}")
        layers.append(cur)
    return layers


def backtrack(layers, state):
    """从最后一帧的某个状态往回找出一种到达它的按法。"""
    out = []
    for i in range(len(layers) - 1, 0, -1):
        state, choice, _ = layers[i][state]
        out.append(choice)
    return out[::-1]


def extreme_x(px, cx, vx, frames, move):
    """一直按同一个方向 frames 帧后的 (整数位置, 余量, 横速)。"""
    px, cx, vx = int(px), f32(cx), f32(vx)
    for _ in range(frames):
        vx = air_step_x(vx, move)
        px, cx = move_axis(px, cx, vx)
    return px, cx, vx


def _ok(v, lo, hi):
    return (lo is None or v >= lo) and (hi is None or v <= hi)


def reach_x(start, frames, spec):
    """横向：第 frames 帧能不能到指定的像素区间。返回结论、数量，到不了时给出差多少。"""
    moves = tuple(spec.get("moves", (-1, 0, 1)))
    if (not moves or any(type(m) is not int or m not in (-1, 0, 1) for m in moves)
            or len(set(moves)) != len(moves)):
        raise ValueError("moves 应为不重复的 -1、0、1 的非空子集")
    final = spec.get("final")
    f_lo, f_hi = _band(final)
    layers = layers_x(start["px"], start.get("cx", 0.0), start["vx"], frames, moves, final, spec.get("path"))
    hits = {s: v for s, v in layers[-1].items()
            if f_lo <= s[0] <= f_hi and _ok(s[2], spec.get("min_vx"), spec.get("max_vx"))}
    out = {"feasible": bool(hits), "states": len(hits), "plans": sum(v[2] for v in hits.values())}
    if hits:
        out["final_px"] = [min(s[0] for s in hits), max(s[0] for s in hits)]
        out["final_vx"] = [min(s[2] for s in hits), max(s[2] for s in hits)]
    else:
        far = extreme_x(start["px"], start.get("cx", 0.0), start["vx"], frames, max(moves))
        near = extreme_x(start["px"], start.get("cx", 0.0), start["vx"], frames, min(moves))
        out["farthest"], out["nearest"] = far[0] + far[1], near[0] + near[1]
        if far[0] < f_lo:
            out["why"] = "一直朝正方向按也到不了"
            out["short_px"] = (f_lo - 0.5) - out["farthest"]
        elif near[0] > f_hi:
            out["why"] = "一直朝负方向按也会越过去"
            out["over_px"] = out["nearest"] - (f_hi + 0.5)
        else:
            out["why"] = "位置够得着，但没有按法同时满足全部条件（速度下限、中途的界，或者正好落不到这些像素上）"
    return out, layers, hits


def reach_y(start, frames, spec):
    """纵向：第 frames 帧脚底能不能在指定的像素区间，纵速是否在要求的范围里。"""
    final = spec.get("final")
    f_lo, f_hi = _band(final)
    layers = layers_y(start["py"], start.get("cy", 0.0), start["vy"], frames, start.get("var_timer", 0.0),
                      start.get("var_speed", 0.0), bool(start.get("auto_jump", False)), spec.get("path"),
                      initial_held=spec.get("initial_held"))
    last = layers[-1]
    hits = {s: v for s, v in last.items()
            if f_lo <= s[0] <= f_hi and _ok(s[2], spec.get("min_vy"), spec.get("max_vy"))}
    out = {"feasible": bool(hits), "states": len(hits), "plans": sum(v[2] for v in hits.values())}
    if hits:
        out["final_py"] = [min(s[0] for s in hits), max(s[0] for s in hits)]
        out["final_vy"] = [min(s[2] for s in hits), max(s[2] for s in hits)]
    elif not last:
        out["why"] = "所有按法都在中途越过了给定的界"
    else:
        ys = sorted({s[0] for s in last})
        out["reachable_py"] = [ys[0], ys[-1]]
        if ys[-1] < f_lo:
            out["why"], out["short_px"] = "这一帧还没落到那么低", f_lo - ys[-1]
        elif ys[0] > f_hi:
            out["why"], out["over_px"] = "这一帧已经落过头了", ys[0] - f_hi
        else:
            out["why"] = "高度够得着，但没有按法同时满足全部条件（纵速范围，或者正好落不到这些像素上）"
    return out, layers, hits
