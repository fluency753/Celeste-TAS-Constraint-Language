"""高速自由飞行段中的短脉冲。横向用松键矩，纵向用单精度步进，不做碰撞预测。"""

from dataclasses import dataclass
from functools import lru_cache

from .float32 import f32
from .moments import Flight
from .physics import MAX_FALL, air_step_y, move_axis


@dataclass(frozen=True)
class Vertical:
    """脚底整数位置和余量分开给出。只允许可变跳结束后、无自动跳的飞行。"""

    y: int
    counter: float
    vy: float

    def __post_init__(self):
        if type(self.y) is not int or not -.5 <= self.counter <= .5 or not -200 <= self.vy < MAX_FALL:
            raise ValueError("需要整数 Y、半像素内的余量和正常空中竖速")

    def step(self, held):
        vy, _ = air_step_y(f32(self.vy), held, False, 0, 0)
        if vy >= MAX_FALL:
            raise ValueError("进入最大下落速度区间，请拆段")
        y, counter = move_axis(self.y, f32(self.counter), vy)
        return Vertical(y, counter, vy)


@dataclass(frozen=True)
class Pulse:
    offset: int
    width: int
    key: str

    def apply(self, frames):
        """只替换窗口内的连续一段，长度不变。"""
        end = self.offset + self.width
        if not 0 <= self.offset <= end <= len(frames):
            raise ValueError("脉冲越界")
        return tuple(frames[:self.offset]) + (self.key,)*self.width + tuple(frames[end:])


def pulses(steps, keys, max_width=3):
    """包含不改。窗口后的同键输入也可延长脉冲；只投影前 steps 步。"""
    if type(steps) is not int or type(max_width) is not int or not 1 <= max_width <= steps:
        raise ValueError("脉冲宽度应在 1..steps")
    keys = tuple(keys)
    if len(set(keys)) != len(keys):
        raise ValueError("键型重复")
    yield Pulse(0, 0, "")
    for width in range(1, max_width+1):
        for key in keys:
            for offset in range(steps-width+1):
                yield Pulse(offset, width, key)


def aim(flight: Flight, vertical: Vertical, baseline, candidates, *, target_y, target_x, forward="R"):
    """用整数 Y 过滤，再按投影 X 到目标的距离排序。相同投影的输入都交还调用者。"""
    if forward not in ("L", "R") or type(target_y) is not int:
        raise ValueError("需要前进方向和整数目标 Y")
    if (len(baseline) < flight.steps or flight.fixed or flight.release_limit is not None
            or flight.free != tuple(range(flight.steps))):
        raise ValueError("仅支持全程高速、所有移动步都能调方向的前缀")

    @lru_cache(maxsize=None)
    def height(held):
        state = vertical
        for jump in held:
            state = state.step(jump)
        return state.y

    choices = []
    for pulse in candidates:
        keys = pulse.apply(baseline)[:flight.steps]
        if any(set(k) - set("LRDJK") or ("L" in k and "R" in k) for k in keys):
            raise ValueError("只支持左右、下和跳键")
        if height(tuple("J" in k or "K" in k for k in keys)) != target_y:
            continue
        # 反向和松键在始终超速的假设下减速相同，但实际按键与后续轨迹不能合并。
        releases = [w for w, key in zip(flight.weights, keys) if forward not in key]
        x = flight.position.at(len(releases), sum(releases))
        choices.append((abs(x-target_x), pulse))
    return [p for _, p in sorted(choices, key=lambda x: x[0])]
