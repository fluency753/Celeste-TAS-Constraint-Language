"""契约：平冲（空中水平冲刺，从按下到结束的 15 个输入帧）。

说的是什么：按下冲刺那一帧速度清零；接着冻结 3 帧；之后 10 帧保持冲刺速度；再下一帧变成结束速度、回到普通状态。
"""

from fractions import Fraction

from ctcl.float32 import DT, f32
from ctcl.physics import DASH_FRAMES, DASH_FREEZE_FRAMES, DASH_SPEED, END_DASH_SPEED, air_step_x, move_axis, sign

from .common import Body, inside, start_fields

NAME = "dash_horizontal"
TITLE = "平冲：空中水平冲刺"
CLOCK = "输入帧 15 个，其中冻结 3 个，所以计时帧是 12 个。"
DOMAIN = [
    "起点是普通状态、在空中、没蹲，有至少 1 次冲刺，冲刺冷却为 0",
    "全程不碰任何地形和实体；脚下 3 像素内没有地面，附近没有单向平台",
    "按下冲刺后的前 5 帧方向键不变（冲刺方向在冻结结束那一帧才定）",
    "方向键是左、右或不按（不按时朝面对的方向冲）；不按上、下、跳、抓",
    "冲前横速在 ±400 以内，纵速在 -200 到 160 之间",
    "没拿东西，不在水里，房间没有风",
    "冲刺途中不碰任何会让游戏停顿的东西（核心开关、冲刺水晶等；停顿的帧不算在 10 帧里）",
]
TOTAL = 1 + DASH_FREEZE_FRAMES + DASH_FRAMES + 1


def predict(case, freeze=DASH_FREEZE_FRAMES, dash_frames=DASH_FRAMES, keep_faster=True, friction_first=False, move=move_axis):
    f = case["set"]
    vx0, vy0 = f["Speed"]
    d = case["meta"]["dir"]
    body = Body(f)
    before = air_step_x(vx0, d if case["meta"]["held"] else 0) if friction_first else vx0
    speed = d * DASH_SPEED
    if keep_faster and sign(before) == d and abs(before) > DASH_SPEED:
        speed = before
    rows = [body.row(0.0, 0.0, "Dash")]                 # 按下的那一帧：速度清零，不移动
    for _ in range(freeze):
        rows.append(body.row(0.0, 0.0, "Dash"))         # 冻结帧：什么都不变
    for _ in range(dash_frames):
        body.x, body.cx = move(body.x, body.cx, speed)
        body.y, body.cy = move(body.y, body.cy, 0.0)
        rows.append(body.row(speed, 0.0, "Dash"))
    end_speed = d * END_DASH_SPEED
    body.x, body.cx = move(body.x, body.cx, end_speed)
    body.y, body.cy = move(body.y, body.cy, 0.0)
    rows.append(body.row(end_speed, 0.0, "Normal"))
    rows = rows[:len(case["inputs"])]
    while len(rows) < len(case["inputs"]):              # 写错的版本可能短了，补上最后一行以便比较
        rows.append(rows[-1])
    return {"rows": rows, "end": body.end()}


def real_distance(case, ideal: bool):
    """实数版：15 个输入帧的总位移（绝对值，分数）。"""
    vx0 = Fraction(case["set"]["Speed"][0])
    d = case["meta"]["dir"]
    speed = Fraction(240)
    if sign(vx0) == d and abs(vx0) > 240:
        speed = abs(vx0)
    dt = Fraction(1, 60) if ideal else Fraction(DT)
    return (10 * speed + 160) * dt


def generate(rng, site, n_cases: int, boundary: bool = False):
    air = site["air"]
    cases = []
    while len(cases) < n_cases:
        facing = rng.choice((-1, 1))
        held = rng.choice((-1, 0, 1))
        d = held if held else facing
        vx0 = f32(rng.uniform(-400.0, 400.0))
        vy0 = f32(rng.uniform(-200.0, 160.0))
        if boundary:
            # 冲前横速贴着 240（保留冲前速度的门槛），同向或反向
            vx0 = rng.choice((-1, 1)) * f32(240.0 + rng.randint(-3, 3) * 1.52587890625e-05)
        cx, cy = f32(rng.uniform(-0.5, 0.5)), f32(rng.uniform(-0.5, 0.5))
        key = {1: "R,X", -1: "L,X", 0: "X"}[held]
        inputs = [key] * TOTAL
        meta = {"kind": "boundary" if boundary else "dash", "dir": d, "held": held, "n": TOTAL}
        extra = {"Facing": "Right" if facing > 0 else "Left"}
        probe = {"set": start_fields(0, 0, cx, cy, vx0, vy0, **extra), "inputs": inputs, "meta": meta}
        xs = [r[0] for r in predict(probe)["rows"]] + [0.0]
        lo_x = int(air["x0"] + 8 - min(xs)) + 1
        hi_x = int(air["x0"] + air["w"] - 8 - max(xs)) - 1
        if lo_x > hi_x:
            continue
        x = rng.randint(lo_x, hi_x)
        y = rng.randint(air["y0"] + 20, air["y0"] + air["h"] - 12)
        case = {"set": start_fields(x, y, cx, cy, vx0, vy0, **extra), "inputs": inputs, "site": site["name"], "meta": meta}
        if not inside(predict(case)["rows"], air):
            continue
        cases.append(case)
    return cases


MUTANTS = {
    "冲刺速度只保持 9 帧": lambda c: predict(c, dash_frames=9),
    "冲刺速度保持 11 帧": lambda c: predict(c, dash_frames=11),
    "只冻结 2 帧": lambda c: predict(c, freeze=2),
    "不保留更快的冲前横速": lambda c: predict(c, keep_faster=False),
    "按下冲刺那一帧先扣一帧摩擦": lambda c: predict(c, friction_first=True),
}
