"""契约：普通跳（空中纵向）。

说的是什么：从平地起跳后，以及一般地在空中时，纵速和高度逐帧怎么变。
包含：起跳帧、可变跳（按住跳维持起跳纵速）、重力、半重力、最大下落速度。
"""

from fractions import Fraction

from ctcl.float32 import DT, approach, f32
from ctcl.physics import (GRAVITY, GRAVITY_HALF, HALF_GRAV_THRESHOLD, JUMP_SPEED, MAX_FALL, VAR_JUMP_TIME,
                          air_step_y, move_axis)

from .common import Body, inside, keys_of, start_fields

NAME = "jump_vertical"
TITLE = "普通跳：空中纵向"
CLOCK = "计时帧。这段没有冻结，计时帧等于输入帧。"
DOMAIN = [
    "普通状态，不碰任何地形和实体（头顶净空足够，落地之前结束）",
    "平地起跳的用例：站在不动的地面上、没蹲、横速为 0，第 1 帧按下跳",
    "空中的用例：起点的纵速在 ±200 以内，可变跳计时不超过 0.25 秒",
    "每帧只按跳或不按；不按方向、冲刺、抓；不按下（没有加速下落）",
    "身体左右 3 像素内没有墙（否则空中再按跳会变成墙跳，贴墙下落也另有规则），最大下落速度是 160",
    "没拿东西，不在水里，房间没有风，不是太空的特殊物理",
    "帧数不超过 36",
]
N_MAX = 36


def predict(case, step_y=air_step_y, var_time=VAR_JUMP_TIME, move=move_axis):
    f = case["set"]
    vx, vy = f["Speed"]
    var_timer, var_speed, auto = f["varJumpTimer"], f["varJumpSpeed"], f["AutoJump"]
    body = Body(f)
    rows = []
    for i, frame_input in enumerate(case["inputs"]):
        held = "J" in keys_of(frame_input)
        if i == 0 and case["meta"]["kind"] == "ground":
            # 起跳帧：站在地上所以这一帧没有重力；起跳把纵速设成 -105，开始可变跳计时
            vy, var_timer, var_speed, auto = JUMP_SPEED, var_time, JUMP_SPEED, False
        else:
            vy, var_timer = step_y(vy, held, auto, var_timer, var_speed)
        body.x, body.cx = move(body.x, body.cx, vx)
        body.y, body.cy = move(body.y, body.cy, vy)
        rows.append(body.row(vx, vy, "Normal"))
    return {"rows": rows, "end": body.end()}


def real_rise(case):
    """实数版（理想常数：重力每帧 15、半重力 7.5、每帧时长 1/60）逐帧累加，返回上升量（向上为正，分数）。

    只对平地起跳的用例有定义。这是"理想步进"，不是闭式公式；闭式留到阶段 2。
    """
    dt = Fraction(1, 60)
    vy, timer, total = Fraction(-105), Fraction(1, 5), Fraction(0)
    for i, frame_input in enumerate(case["inputs"]):
        held = "J" in keys_of(frame_input)
        if i > 0:
            if timer > 0:
                timer -= dt
            g = Fraction(15, 2) if abs(vy) < 40 and held else Fraction(15)
            vy = min(vy + g, Fraction(160))
            if timer > 0:
                if held:
                    vy = min(vy, Fraction(-105))
                else:
                    timer = Fraction(0)
        total += vy * dt
    return -total


def _hold_pattern(rng, n):
    """第 1 帧一定按着跳。多数是"按住若干帧后松开"，少数松开后又按住（会重新触发半重力）。"""
    h = rng.randint(1, n)
    held = [i < h for i in range(n)]
    if rng.random() < 0.3:
        for i in range(h, n):
            if rng.random() < 0.4:
                held[i] = True
    return held


def generate(rng, site, n_cases: int, boundary: bool = False):
    air, ground = site["air"], site["ground"]
    cases = []
    while len(cases) < n_cases:
        if rng.random() < 0.4:
            # 平地起跳
            n = rng.randint(2, N_MAX)
            held = _hold_pattern(rng, n)
            if boundary:
                held = [i < rng.choice((11, 12, 13, 14)) for i in range(n)]   # 松开的时刻贴着可变跳结束的那一帧
            inputs = ["J" if h else "" for h in held]
            x = rng.randint(ground["x_min"], ground["x_max"])
            cx = f32(rng.uniform(-0.5, 0.5))
            case = {"set": start_fields(x, ground["y"], cx, 0.0, 0.0, 0.0), "inputs": inputs, "site": site["name"],
                    "meta": {"kind": "ground", "n": n}}
            rows = predict(case)["rows"]
            keep = n
            for i, r in enumerate(rows):          # 落回地面之前结束
                if r[1] > ground["y"] - 1.0:
                    keep = i
                    break
            if keep < 2:
                continue
            case["inputs"] = inputs[:keep]
            case["meta"]["n"] = keep
        else:
            # 空中任意纵向状态
            n = rng.randint(1, 30)
            vy0 = f32(rng.uniform(-200.0, 200.0))
            var_timer = 0.0 if rng.random() < 0.4 else f32(rng.uniform(0.0, 0.25))
            var_speed = rng.choice((-105.0, -160.0, f32(rng.uniform(-200.0, -20.0))))
            auto = rng.random() < 0.3
            if boundary:
                pick = rng.randrange(3)
                if pick == 0:      # 纵速正好在半重力门槛 ±40，或差一个最小间隔
                    vy0 = rng.choice((-1, 1)) * f32(40.0 + rng.randint(-2, 2) * 3.814697265625e-06)
                elif pick == 1:    # 可变跳计时正好剩一帧左右
                    var_timer = f32(DT * rng.choice((1, 2)) + rng.randint(-2, 2) * 1.862645149230957e-09)
                else:              # 纵速贴着最大下落速度
                    vy0 = f32(160.0 + rng.randint(-3, 3) * 1.52587890625e-05)
            held = [rng.random() < 0.5 for _ in range(n)]
            if rng.random() < 0.5:   # 一半用例用成段的按住和松开
                cut = rng.randint(0, n)
                first = rng.random() < 0.5
                held = [(i < cut) == first for i in range(n)]
            inputs = ["J" if h else "" for h in held]
            cx, cy = f32(rng.uniform(-0.5, 0.5)), f32(rng.uniform(-0.5, 0.5))
            probe = {"set": start_fields(0, 0, cx, cy, 0.0, vy0, varJumpTimer=var_timer, varJumpSpeed=var_speed, AutoJump=auto),
                     "inputs": inputs, "meta": {"kind": "air"}}
            ys = [r[1] for r in predict(probe)["rows"]] + [0.0]
            lo_y = int(air["y0"] + 16 - min(ys)) + 1
            hi_y = int(air["y0"] + air["h"] - 6 - max(ys)) - 1
            if lo_y > hi_y:
                continue
            x = rng.randint(air["x0"] + 10, air["x0"] + air["w"] - 10)
            y = rng.randint(lo_y, hi_y)
            case = {"set": start_fields(x, y, cx, cy, 0.0, vy0, varJumpTimer=var_timer, varJumpSpeed=var_speed, AutoJump=auto),
                    "inputs": inputs, "site": site["name"], "meta": {"kind": "boundary" if boundary else "air", "n": n}}
            if case["meta"]["kind"] == "boundary":
                case["meta"]["kind"] = "air"
                case["meta"]["boundary"] = True
            if not inside(predict(case)["rows"], air):
                continue
        cases.append(case)
    return cases


# ---- 故意写错的版本 ----

def _gravity_1pct(vy, held, auto, t, vs):
    if t > 0:
        t = f32(t - DT)
    half = abs(vy) < HALF_GRAV_THRESHOLD and (held or auto)
    vy = approach(vy, MAX_FALL, f32((GRAVITY_HALF if half else GRAVITY) * 1.01))
    if t > 0:
        if auto or held:
            vy = min(vy, vs)
        else:
            t = 0.0
    return vy, t


def _half_at_threshold(vy, held, auto, t, vs):
    if t > 0:
        t = f32(t - DT)
    half = abs(vy) <= HALF_GRAV_THRESHOLD and (held or auto)
    vy = approach(vy, MAX_FALL, GRAVITY_HALF if half else GRAVITY)
    if t > 0:
        if auto or held:
            vy = min(vy, vs)
        else:
            t = 0.0
    return vy, t


def _half_ignores_auto(vy, held, auto, t, vs):
    if t > 0:
        t = f32(t - DT)
    half = abs(vy) < HALF_GRAV_THRESHOLD and held
    vy = approach(vy, MAX_FALL, GRAVITY_HALF if half else GRAVITY)
    if t > 0:
        if auto or held:
            vy = min(vy, vs)
        else:
            t = 0.0
    return vy, t


def _release_keeps_timer(vy, held, auto, t, vs):
    if t > 0:
        t = f32(t - DT)
    half = abs(vy) < HALF_GRAV_THRESHOLD and (held or auto)
    vy = approach(vy, MAX_FALL, GRAVITY_HALF if half else GRAVITY)
    if t > 0 and (auto or held):
        vy = min(vy, vs)
    return vy, t


def _timer_check_before_decrement(vy, held, auto, t, vs):
    live = t > 0
    if t > 0:
        t = f32(t - DT)
    half = abs(vy) < HALF_GRAV_THRESHOLD and (held or auto)
    vy = approach(vy, MAX_FALL, GRAVITY_HALF if half else GRAVITY)
    if live:
        if auto or held:
            vy = min(vy, vs)
        else:
            t = 0.0
    return vy, t


MUTANTS = {
    "重力偏大 1%": lambda c: predict(c, step_y=_gravity_1pct),
    "半重力门槛含 40": lambda c: predict(c, step_y=_half_at_threshold),
    "半重力不认自动跳": lambda c: predict(c, step_y=_half_ignores_auto),
    "松开跳后可变跳计时不清零": lambda c: predict(c, step_y=_release_keeps_timer),
    "可变跳多压住一帧": lambda c: predict(c, step_y=_timer_check_before_decrement),
    "可变跳时间少一帧": lambda c: predict(c, var_time=f32(0.2 - DT)),
}
