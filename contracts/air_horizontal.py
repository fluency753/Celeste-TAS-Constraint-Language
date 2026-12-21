"""契约：空中横向（高速飞行）。

说的是什么：普通状态、在空中飞行的 n 帧里，横速和横向位置怎么变。
SheKong 草稿里的 FastRight 是它的特例（全程超过 90、只有"按住前进"和"松开"两种输入）。
"""

from fractions import Fraction

from ctcl.float32 import DT, approach, f32
from ctcl.physics import (AIR, MAX_RUN, RATE_AIR_ACCEL, RATE_AIR_REDUCE, air_step_x, air_step_y,
                          move_axis, sign)

from .common import Body, inside, move_x_of, start_fields

NAME = "air_horizontal"
TITLE = "空中横向：高速飞行"
CLOCK = "计时帧。这段没有冻结，计时帧等于输入帧。"
DOMAIN = [
    "全程是普通状态、在空中，不碰任何地形和实体",
    "没拿东西，不在水里，房间没有风，不是太空或冰冷核心的特殊物理",
    "每帧只按左、右或不按；不按跳、冲刺、抓、上、下",
    "起点的保速、强制方向、wall boost 计时都是 0",
    "横速绝对值不超过 450，帧数不超过 30",
]
N_MAX = 30
V_MAX = 450.0


def predict(case, step_x=air_step_x, move=move_axis, move_before_update=False):
    """浮点版：逐帧给出 (x, y, vx, vy, 状态)。可选参数只给"故意写错的版本"用。"""
    f = case["set"]
    vx, vy = f["Speed"]
    body = Body(f)
    rows = []
    for frame_input in case["inputs"]:
        old = (vx, vy)
        vx = step_x(vx, move_x_of(frame_input))
        vy, _ = air_step_y(vy, False, False, 0.0, 0.0)
        mv = old if move_before_update else (vx, vy)
        body.x, body.cx = move(body.x, body.cx, mv[0])
        body.y, body.cy = move(body.y, body.cy, mv[1])
        rows.append(body.row(vx, vy, "Normal"))
    return {"rows": rows, "end": body.end()}


def in_fast_form(case) -> bool:
    """这个用例能不能用压缩公式：全程横速绝对值大于 90，且输入只有"按住前进"和"松开"。"""
    vx = case["set"]["Speed"][0]
    d = sign(vx)
    if d == 0 or abs(vx) <= MAX_RUN:
        return False
    for frame_input in case["inputs"]:
        m = move_x_of(frame_input)
        if m == -d:
            return False
        vx = air_step_x(vx, m)
        if abs(vx) <= MAX_RUN:
            return False
    return True


def real(case, ideal: bool):
    """实数版（压缩公式）。返回 (末速度的绝对值, 位移的绝对值)，都是分数。

    n 帧里松开 k 帧，w 是每个松开的帧各影响了多少次移动之和：
        末速度 = v0 - a*n - b*k
        位移   = (n*v0 - a*n*(n+1)/2 - b*w) * dt
    ideal=True 用理想常数 a=13/3、b=13/2、dt=1/60（SheKong 的写法）；
    ideal=False 用游戏里单精度常数的精确值，只剩逐帧舍入的误差。
    """
    v0 = Fraction(abs(case["set"]["Speed"][0]))
    d = sign(case["set"]["Speed"][0])
    n = len(case["inputs"])
    released = [i + 1 for i, s in enumerate(case["inputs"]) if move_x_of(s) != d]
    k = len(released)
    w = sum(n - j + 1 for j in released)
    if ideal:
        a, b, dt = Fraction(13, 3), Fraction(13, 2), Fraction(1, 60)
    else:
        a = Fraction(RATE_AIR_REDUCE)
        b = Fraction(RATE_AIR_ACCEL) - a
        dt = Fraction(DT)
    return v0 - a * n - b * k, (n * v0 - a * n * (n + 1) / 2 - b * w) * dt


def _tie_counter(speed_after_first_step: float, rng) -> float:
    """挑一个余量，让第一帧"余量 + 位移"恰好落在某个整数加 0.5 上（进位点）。挑不出来就返回随机值。"""
    mv = f32(speed_after_first_step * DT)
    for k in (round(mv - 0.5), round(mv + 0.5), round(mv)):
        c = f32(k + 0.5 - mv)
        if -0.5 <= c <= 0.5 and f32(c + mv) == k + 0.5:
            return c
    return f32(rng.uniform(-0.5, 0.5))


def generate(rng, site, n_cases: int, boundary: bool = False):
    """随机用例。boundary=True 时专挑边界：速度贴着 90、余量贴着进位点。"""
    air = site["air"]
    cases = []
    while len(cases) < n_cases:
        n = rng.randint(1, N_MAX)
        d = rng.choice((-1, 1))
        kind = "fast" if rng.random() < 0.7 else "general"
        if kind == "fast":
            v0 = d * f32(rng.uniform(90.001, V_MAX))
            moves = [d if rng.random() < 0.75 else 0 for _ in range(n)]
        else:
            v0 = f32(rng.uniform(-V_MAX, V_MAX))
            moves = [rng.choice((-1, 0, 1)) for _ in range(n)]
        vy0 = f32(rng.uniform(-120.0, 60.0))
        cx, cy = f32(rng.uniform(-0.5, 0.5)), f32(rng.uniform(-0.5, 0.5))
        if boundary:
            pick = rng.randrange(4)
            if pick == 0:      # 速度就在 90 的上下几个最小间隔内
                v0 = d * f32(90.0 + rng.randint(-4, 4) * 7.62939453125e-06)
            elif pick == 1:    # 飞着飞着掉到 90 以下
                v0 = d * f32(rng.uniform(90.001, 90.0 + 4.4 * n))
                moves = [d] * n
            elif pick == 2:    # 第一帧的余量正好落在进位点
                cx = _tie_counter(air_step_x(v0, moves[0]), rng)
            else:              # 余量本身就在 ±0.5
                cx = rng.choice((-0.5, 0.5))
            kind = "boundary"
        inputs = [{1: "R", -1: "L", 0: ""}[m] for m in moves]
        probe = {"set": start_fields(0, 0, cx, cy, v0, vy0), "inputs": inputs}
        rows = predict(probe)["rows"]
        xs = [r[0] for r in rows] + [0.0]
        ys = [r[1] for r in rows] + [0.0]
        lo_x = int(air["x0"] + 8 - min(xs)) + 1
        hi_x = int(air["x0"] + air["w"] - 8 - max(xs)) - 1
        lo_y = int(air["y0"] + 16 - min(ys)) + 1
        hi_y = int(air["y0"] + air["h"] - 6 - max(ys)) - 1
        if lo_x > hi_x or lo_y > hi_y:
            continue
        x, y = rng.randint(lo_x, hi_x), rng.randint(lo_y, hi_y)
        case = {"set": start_fields(x, y, cx, cy, v0, vy0), "inputs": inputs, "site": site["name"],
                "meta": {"kind": kind, "n": n}}
        if not inside(predict(case)["rows"], air):
            continue
        cases.append(case)
    return cases


# ---- 故意写错的版本：对拍台必须把它们全部抓出来 ----

def _reduce_1pct(vx, m):
    if abs(vx) > MAX_RUN and sign(vx) == m:
        return approach(vx, MAX_RUN * m, f32(RATE_AIR_REDUCE * 1.01))
    return approach(vx, MAX_RUN * m, RATE_AIR_ACCEL)


def _accel_round_each_step(vx, m):
    if abs(vx) > MAX_RUN and sign(vx) == m:
        return approach(vx, MAX_RUN * m, RATE_AIR_REDUCE)
    return approach(vx, MAX_RUN * m, f32(f32(1000.0 * AIR) * DT))


def _ignore_direction(vx, m):
    if abs(vx) > MAX_RUN:
        return approach(vx, MAX_RUN * m, RATE_AIR_REDUCE)
    return approach(vx, MAX_RUN * m, RATE_AIR_ACCEL)


def _dt_one_sixtieth_x(vx, m):
    dt = f32(1.0 / 60.0)
    if abs(vx) > MAX_RUN and sign(vx) == m:
        return approach(vx, MAX_RUN * m, f32(400.0 * AIR * dt))
    return approach(vx, MAX_RUN * m, f32(1000.0 * AIR * dt))


def _move_half_up(pos, counter, speed):
    import math
    counter = f32(counter + f32(speed * DT))
    step = math.floor(counter + 0.5)
    if step != 0:
        counter = f32(counter - step)
        pos += step
    return pos, counter


MUTANTS = {
    "回落常数偏大 1%": lambda c: predict(c, step_x=_reduce_1pct),
    "加速度每乘一步就舍入": lambda c: predict(c, step_x=_accel_round_each_step),
    "超速时不看按键方向": lambda c: predict(c, step_x=_ignore_direction),
    "每帧时长当成 1/60": lambda c: predict(c, step_x=_dt_one_sixtieth_x),
    "位置进位改成逢半进一": lambda c: predict(c, move=_move_half_up),
    "先移动再更新速度": lambda c: predict(c, move_before_update=True),
}
