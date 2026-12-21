"""检查原稿是否已违反落台投影。通过不是变体仍满足前提的证明。"""

from .float32 import f32
from .landing import Landing
from .moments import DRAG, DT, LOSS
from .physics import air_step_y, move_axis


def divergence(q: Landing, held, released, trace):
    """trace 为每步末的 (前向位置, Y, 前向速度, VY)，返回首个差异的一基步号和字段。"""
    if not len(held) == len(released) == len(trace) == q.flight.steps:
        raise ValueError("原稿、轨迹与飞行长度必须相同")
    if any(b not in (0, 1) for bits in (held, released) for b in bits):
        raise ValueError("需要持跳位和松方向位")
    f = q.fall
    y, cy = f.y, f32(f.counter)
    vy, timer = f32(f.vy), f32(f.timer)
    x, vx = q.flight.x, q.flight.vx
    for i, (h, r, obs) in enumerate(zip(held, released, trace), 1):
        ox, oy, ovx, ovy = obs
        vx -= DRAG + r*LOSS
        x += vx*DT
        vy, timer = air_step_y(vy, h, f.auto, timer, f32(f.jump_speed))
        y, cy = move_axis(y, cy, vy)
        values = [("x", float(x), ox, .01), ("vx", float(vx), ovx, .01)]
        # 末步可能落地截断竖直位移和速度，不用自由落体的末值作对照。
        if i < q.flight.steps:
            values.extend((("y", y+cy, oy, .01), ("vy", vy, ovy, .01)))
        for name, expected, actual, tolerance in values:
            if actual is None or not abs(expected-actual) <= tolerance:
                return i, name
    return None
