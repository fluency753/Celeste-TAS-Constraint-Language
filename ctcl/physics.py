"""玩家物理的浮点版规则，用来逐位复现。

每个函数对应源码里的一小段，适用范围写在引用它的契约里。数值规则见 ctcl/float32.py：
表达式中间结果按双精度算，存进单精度变量或当参数传出时才舍入。
"""

from .float32 import DT, approach, f32, per_frame

MAX_RUN = 90.0
AIR = f32(0.65)
RATE_AIR_REDUCE = per_frame(400.0, AIR)     # 空中、超速、按住前进：4.333341598…
RATE_AIR_ACCEL = per_frame(1000.0, AIR)     # 空中其余情形：10.833353996…
GRAVITY = per_frame(900.0)                  # 15.000029563…
GRAVITY_HALF = per_frame(900.0, 0.5)        # 7.500014781…
MAX_FALL = 160.0
HALF_GRAV_THRESHOLD = 40.0
JUMP_SPEED = -105.0
VAR_JUMP_TIME = f32(0.2)
DASH_SPEED = 240.0
END_DASH_SPEED = 160.0
DASH_FREEZE_FRAMES = 3
DASH_FRAMES = 10


def sign(v: float) -> int:
    return (v > 0) - (v < 0)


def air_step_x(vx: float, move_x: int) -> float:
    """普通状态、在空中、没拿东西时一帧的横速更新（Player.cs 第 2879–2894 行）。move_x 是这一帧的方向：-1、0、1。"""
    if abs(vx) > MAX_RUN and sign(vx) == move_x:
        return approach(vx, MAX_RUN * move_x, RATE_AIR_REDUCE)
    return approach(vx, MAX_RUN * move_x, RATE_AIR_ACCEL)


def air_step_y(vy: float, jump_held: bool, auto_jump: bool, var_timer: float, var_speed: float):
    """普通状态、在空中一帧的纵速更新（第 743–744、2952–2967 行）。返回 (新纵速, 新的可变跳计时)。

    不含：贴墙下滑、按下加速下落、最大下落速度不是 160 的情形。
    """
    if var_timer > 0:
        var_timer = f32(var_timer - DT)
    half = abs(vy) < HALF_GRAV_THRESHOLD and (jump_held or auto_jump)
    vy = approach(vy, MAX_FALL, GRAVITY_HALF if half else GRAVITY)
    if var_timer > 0:
        if auto_jump or jump_held:
            vy = min(vy, var_speed)
        else:
            var_timer = 0.0
    return vy, var_timer


def move_axis(pos: int, counter: float, speed: float):
    """没有碰撞时一个轴上的移动。位置 = 整数像素 pos + 余量 counter。返回 (pos, counter)。

    每帧把"速度×每帧时长"加进余量，余量四舍五入（恰好一半时取偶数）得到要走的整数像素。
    公开的 Player.cs 里没有这一段，规则是对模拟器测出来的。
    """
    counter = f32(counter + f32(speed * DT))
    step = round(counter)
    if step != 0:
        counter = f32(counter - step)
        pos += step
    return pos, counter


def shown(pos: int, counter: float) -> float:
    """模拟器逐帧给出的坐标：整数位置加余量，按单精度相加。"""
    return f32(pos + counter)
