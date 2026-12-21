"""高速飞行接静态台面。横向为理想有理数，纵向为无碰撞单精度，整体只作经验预测。

适用条件和反例见 results/verify/landing.md（对模拟器逐条核对过）。要点：
- 条件内（静态实心台、普通空中状态、全程高速、没有风和冲刺判定期等）只在"理想位置离判定线
  不到万分之几像素"时出错；envelope 给出宁宽勿错和宁严勿多两个版本。
- 有恒定的风时用 drift 给每步的额外位移。只在一个房间核对过，见上面的文档。
"""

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
    # "ideal" 原样；"outer" 宁宽勿错（真实能落的一定在里面）；"inner" 宁严勿多（报出来的一定真能落）。
    # 只处理横向理想投影和单精度实际值之间的差，不处理条件之外的情形（风、冲刺判定期等）。
    envelope: str = "ideal"
    # 每步在按速度移动之前额外挪的像素，朝前为正。恒定的风：风速 × 0.1 / 60（朝前为正）。
    drift: Fraction = Fraction(0)

    def __post_init__(self):
        if self.envelope not in ("ideal", "outer", "inner"):
            raise ValueError("envelope 只能是 ideal、outer 或 inner")
        if type(self.drift) not in (int, Fraction):
            raise ValueError("drift 请用整数或 Fraction")
        f = self.flight
        if f.fixed or f.free != tuple(range(f.steps)) or f.release_limit is not None:
            raise ValueError("要求每步都能松开方向的普通高速段")
        if any(type(v) is not int for v in (self.left, self.right, self.top)) or self.left >= self.right:
            raise ValueError("台面需要非空整数区间")

    @cached_property
    def slack(self):
        """真实位置比理想投影最多靠前多少像素。

        每帧时长是单精度的 0.0166667，比 1/60 长约百万分之二，所以真实位移总是略大。
        纯算术对照 5.6 万组（1 到 30 步、速度不超过 400）：差值恒为正，且不超过路程的 2.01e-6 倍。
        这里取 2.1e-6 倍再加百万分之一像素。
        """
        travel = self.flight.position.at(0, 0) - self.flight.x
        return abs(travel) * Fraction(21, 10**7) + Fraction(1, 10**6)

    @cached_property
    def _horizontal(self):
        # x[n-1] = x[n] - v[n]/60，仍只用松键次数和权重和。每步先挪 drift，再按速度走。
        n = self.flight.steps
        x, v = self.flight.position.plus(self.drift*n), self.flight.speed
        prev = Linear(x.base-v.base*DT-self.drift, x.count-v.count*DT, x.weight-v.weight*DT)
        half = Fraction(1, 2)
        near, far, late = self.left-3-half, self.right+3+half, self.left-3-half
        if self.envelope == "outer":      # 理想差一点没到近沿的，真实可能已经到了
            near -= self.slack
        elif self.envelope == "inner":    # 理想差一点没过远沿、上一步差一点没踏上的，真实可能已经过了
            far -= self.slack
            late -= self.slack
        return (Band("末步台面重叠", x, near, far),
                Band("上步尚未踏上", prev, high=late))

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
