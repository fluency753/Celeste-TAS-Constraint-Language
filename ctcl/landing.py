"""高速飞行接静态台面。横向为理想有理数，纵向为无碰撞单精度，整体只作经验预测。"""

from dataclasses import dataclass
from fractions import Fraction
from functools import cached_property
from math import ceil, isfinite

from .float32 import DT as FLOAT_DT, f32
from .moments import Band, DT, Flight, Linear
from .physics import air_step_y, move_axis


@dataclass(frozen=True)
class Fall:
    """入口脚底；不支持新起跳、风、墙滑、快速下落或自动跳状态切换。"""

    y: int
    counter: float
    vy: float
    timer: float = 0
    jump_speed: float = 0
    auto: bool = False

    def __post_init__(self):
        if (type(self.y) is not int or not -.5 <= self.counter <= .5
                or not -200 <= self.vy <= 160 or not -FLOAT_DT <= self.timer <= .25
                or not isfinite(self.jump_speed) or type(self.auto) is not bool):
            raise ValueError("需要普通空中状态、整数脚底和半像素内余量")

    def offsets(self, held, top):
        """返回能在末步向下触台的整数入口偏移区间（闭），以及是否须从侧面刚进入。"""
        if not held:
            raise ValueError("至少需要一步")
        y, cy = self.y, f32(self.counter)
        vy, timer = f32(self.vy), f32(self.timer)
        for jump in held:
            prev, down = y, vy >= 0
            vy, timer = air_step_y(vy, jump, self.auto, timer, f32(self.jump_speed))
            y, cy = move_axis(y, cy, vy)
        if vy < 0:
            return
        # 向下穿过台顶时按落地处理。若上一步已在同一高度且非上升，须排除已站上台面。
        lo, hi = top-y, top-prev
        if lo <= hi-int(down):
            yield lo, hi-int(down), False
        if down and lo <= hi:
            yield hi, hi, True


@dataclass(frozen=True)
class Landing:
    """坐标已变换为前进方向为正。台面是 [left,right) 实心像素，角色半宽 4。"""

    flight: Flight
    fall: Fall
    left: int
    right: int
    top: int

    def __post_init__(self):
        f = self.flight
        if f.fixed or f.free != tuple(range(f.steps)) or f.release_limit is not None:
            raise ValueError("要求每步都能松开方向的普通高速段")
        if any(type(v) is not int for v in (self.left, self.right, self.top)) or self.left >= self.right:
            raise ValueError("台面需要非空整数区间")

    @cached_property
    def _horizontal(self):
        # x[n-1] = x[n] - v[n]/60，仍只用松键次数和权重和。
        x, v = self.flight.position, self.flight.speed
        prev = Linear(x.base-v.base*DT, x.count-v.count*DT, x.weight-v.weight*DT)
        half = Fraction(1, 2)
        return (Band("末步台面重叠", x, self.left-3-half, self.right+3+half),
                Band("上步尚未踏上", prev, high=self.left-3-half))

    @cached_property
    def _groups(self):
        return self.flight.window().groups()

    def solve(self, holds, min_speed=None):
        """求原入口的解组和使模型有解的最近入口整像素平移，保持速度、余量和时限。"""
        holds = tuple(tuple(h) for h in holds)
        if (not holds or len(set(holds)) != len(holds)
                or any(len(h) != self.flight.steps or any(b not in (0, 1) for b in h) for h in holds)):
            raise ValueError("持跳方案须非空、不重复、与飞行等长且只含 0/1")
        contact, late = self._horizontal
        speed = () if min_speed is None else (Band("末速", self.flight.speed, low=min_speed),)
        vertical = {False: [], True: []}
        for h in holds:
            for lo, hi, edge in self.fall.offsets(h, self.top):
                vertical[edge].append((h, min(max(0, lo), hi)))

        branches = []
        shifts = []
        for edge, rows in vertical.items():
            if not rows:
                continue
            hs = tuple(h for h, dy in rows if dy == 0)
            guards = (contact, late) if edge else (contact,)
            dy = min((dy for _, dy in rows), key=abs)
            count = 0
            for key, multiplicity in self._groups.items():
                if speed and not speed[0].accepts(*key):
                    continue
                x = contact.expr.at(*key)
                lo, hi = ceil(contact.low-x), ceil(contact.high-x)-1
                if edge:
                    hi = min(hi, ceil(late.high-late.expr.at(*key))-1)
                if lo <= hi:
                    dx = min(max(0, lo), hi)
                    shifts.append((dx, dy))
                    if dx == 0:
                        count += multiplicity
            if hs and count:
                branches.append((hs, self.flight.window(*guards, *speed), count))
        shift = min(shifts, key=lambda p: (abs(p[0])+abs(p[1]), p), default=None)
        return Solution(tuple(branches), shift)


@dataclass(frozen=True)
class Solution:
    branches: tuple
    # 一组使模型有解的最小 L1 入口平移；None 表示仅平移不够，不代表游戏中无解。
    shift: tuple[int, int] | None

    @property
    def count(self):
        return sum(len(holds)*n for holds, _, n in self.branches)

    def patterns(self):
        """按需展开 (持跳位串, 松方向位串)，不合并同一理想状态的不同输入。"""
        for holds, window, _ in self.branches:
            for releases in window.patterns():
                for held in holds:
                    yield held, releases
