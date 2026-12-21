"""核心章的弹跳块（火模式，俗称岩浆块）：被踩到之后每一次更新在哪、给多少借速。

只管"火模式、块停在原位、从顶面被踩到"这一种触发。输入是玩家这一帧自己更新之后的整数碰撞箱。
适用条件和反例见 results/verify/bounce_block.md（对模拟器逐帧核对过）。

时间线（u0 是触发的那次更新，只数块真的更新了的帧，冻结帧不算）：
    u0          触发，这一次不动
    u0+1..u0+12 蓄力：朝"原位 − 方向 × 10"退，速度 80 起每次减 10 到 40
    u0+12       蓄力的最后一步走完后转入弹出，速度归零
    u0+13 起    弹出：速度每次加 13.33 到 140，朝"原位 + 方向 × 24"走；借速 = 这一步的位移方向 × min(速度 × 3, 200)，横向再乘 0.75
    结束        某次弹出更新时块上没有人，或者走到了终点。这一次更新照常移动，然后结束
"""

from dataclasses import dataclass
from functools import cached_property
from math import sqrt

from .float32 import DT, approach, f32


@dataclass(frozen=True)
class Block:
    x: int
    y: int
    width: int
    height: int

    def __post_init__(self):
        if any(type(v) is not int for v in (self.x, self.y, self.width, self.height)) or min(self.width, self.height) <= 0:
            raise ValueError("需要整数位置和正的尺寸")

    def touched_from_top(self, px: int, py: int, vy: float) -> bool:
        """玩家更新后的中心 X、脚底 Y 和纵速。站在顶面上（脚底等于块顶）、左右至少搭上 1 像素、没有在上升。"""
        return py == self.y and px + 4 > self.x and px - 4 < self.x + self.width and vy >= 0

    def direction(self, px: int, py: int, height: int = 11):
        """弹出方向：从块的中心指向玩家碰撞箱的中心，取单位向量（单精度）。height 是碰撞箱高度，普通 11、蹲着 6。"""
        dx = f32(px - (self.x + self.width / 2.0))
        dy = f32((py - height / 2.0) - (self.y + self.height / 2.0))
        norm = f32(sqrt(f32(dx * dx + dy * dy)))
        if norm == 0:
            raise ValueError("中心重合，方向没有定义")
        return f32(dx / norm), f32(dy / norm)

    def bounce(self, px: int, py: int, height: int = 11):
        return Bounce(self, self.direction(px, py, height))


def _toward(pos, counter, target, amount):
    """沿直线朝 target 走至多 amount（两个轴一起算，不是各走各的）。返回新的 (整数位置, 余量)，都是两个分量。

    取整规则同玩家：把这一步的位移加进余量，余量四舍五入，恰好一半取偶数。
    """
    ex, ey = f32(pos[0] + counter[0]), f32(pos[1] + counter[1])
    dx, dy = f32(target[0] - ex), f32(target[1] - ey)
    length = f32(sqrt(f32(f32(dx * dx) + f32(dy * dy))))
    if (ex, ey) == tuple(target) or amount == 0:
        goal = (ex, ey)
    elif length < amount:
        goal = tuple(target)
    else:   # 运算次序同样是对着模拟器挑的：这里先取倒数再乘，换成直接除会有个别帧的余量差一位
        inv = f32(1.0 / length)
        goal = (f32(ex + f32(f32(dx * inv) * amount)), f32(ey + f32(f32(dy * inv) * amount)))
    new_pos, new_cnt = [], []
    for i in (0, 1):
        c = f32(counter[i] + f32(goal[i] - pos[i] - counter[i]))
        step = round(c)
        new_pos.append(pos[i] + step)
        new_cnt.append(f32(c - step))
    return new_pos, new_cnt


@dataclass(frozen=True)
class Bounce:
    block: Block
    dir: tuple

    WINDUP_UPDATES = 12
    FULL_LIFT_AFTER = 5     # 弹出的第 5 次更新起借速到顶

    @cached_property
    def _track(self):
        b, (dx, dy) = self.block, self.dir
        pos, cnt = [b.x, b.y], [0.0, 0.0]
        out = [((b.x, b.y), 80.0, (0.0, 0.0), "蓄力")]          # age 0：触发，不动
        speed = 80.0
        wind = (f32(b.x - f32(dx * 10.0)), f32(b.y - f32(dy * 10.0)))
        for age in range(1, self.WINDUP_UPDATES + 1):
            speed = approach(speed, 40.0, f32(600.0 * DT))
            pos, cnt = _toward(pos, cnt, wind, f32(speed * DT))
            out.append((tuple(pos), speed, (0.0, 0.0), "蓄力" if age < self.WINDUP_UPDATES else "弹出"))
        speed = 0.0
        goal = (f32(b.x + f32(dx * 24.0)), f32(b.y + f32(dy * 24.0)))
        for age in range(self.WINDUP_UPDATES + 1, self.WINDUP_UPDATES + 40):
            speed = approach(speed, 140.0, f32(800.0 * DT))
            before = (f32(pos[0] + cnt[0]), f32(pos[1] + cnt[1]))
            pos, cnt = _toward(pos, cnt, goal, f32(speed * DT))
            # 借速的方向取这一步实际走出的位移（单精度），不是触发时定下的方向，所以末几位会逐帧抖动
            mx, my = f32(f32(pos[0] + cnt[0]) - before[0]), f32(f32(pos[1] + cnt[1]) - before[1])
            length = f32(sqrt(mx * mx + my * my))
            scale = min(f32(speed * 3.0), 200.0)
            if length == 0:
                lift = (0.0, 0.0)
            else:   # 这个运算次序是对着模拟器的 162 帧挑出来的，换一种次序末位就会差
                lift = (f32(f32(f32(mx / length) * scale) * 0.75), f32(f32(my / length) * scale))
            arrived = f32(pos[0] + cnt[0]) == goal[0] and f32(pos[1] + cnt[1]) == goal[1]
            out.append((tuple(pos), speed, lift, "到头" if arrived else "弹出"))
            if arrived:
                break
        return tuple(out)

    @property
    def last_age(self):
        """没人离开时，块走到终点的那次更新。"""
        return len(self._track) - 1

    def position(self, age: int):
        """触发后第 age 次更新结束时块的整数位置。假定到那时为止块上一直有人（否则弹出已经提前结束）。"""
        return self._at(age)[0]

    def lift(self, age: int):
        """触发后第 age 次更新结束时块给的借速 (横, 纵)，像素每秒。蓄力期间是 0。"""
        return self._at(age)[2]

    def _at(self, age):
        if type(age) is not int or not 0 <= age <= self.last_age:
            raise ValueError("只支持从触发到走完这一次弹出")
        return self._track[age]

    @property
    def full_lift_from(self):
        """借速到顶的最早一次更新：触发后第 17 次。之后起跳都拿到同样的借速。"""
        return self.WINDUP_UPDATES + self.FULL_LIFT_AFTER
