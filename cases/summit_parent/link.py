"""揭晓后的条件投影，仅用于 7A c-03 的同向连续两块。"""

from dataclasses import dataclass
from itertools import product
from math import sqrt

from ctcl.constants import value
from ctcl.moments import DRAG


@dataclass(frozen=True)
class Link:
    steps: int
    jump: int
    deadline: int = 83

    def __post_init__(self):
        if (any(type(v) is not int for v in (self.steps, self.jump, self.deadline))
                or not 1 <= self.jump <= 6 or not 10 <= self.steps <= 18
                or not self.steps+65 <= self.deadline <= self.steps+73):
            raise ValueError("超出本例的二跳或平冲步数范围")

    @property
    def flat(self):
        # t51 出梦，n 次普通更新，斜冲占 12 计时，平冲启动 1 计时。
        return self.deadline-51-self.steps-13

    def projected_x(self, x=192+2/3):
        """无阻挡时在目标更新末的中心；要过 X324 才会从左触块。"""
        n = self.steps
        extra = value("JumpHBoost")
        distance = n*280-DRAG*n*(n+1)/2 + extra*(n-self.jump+1)
        inherited = 280+extra-DRAG*n
        diagonal = 10*inherited + float(value("EndDashSpeed"))/sqrt(2)
        return x+(float(distance)+diagonal+240*self.flat)/60

    def max_y(self, ledge=88):
        """第一块出梦更新结束时的脚高上界估计。Y 向下；近半像素需实测。"""
        n = self.steps
        # 换跳当步起按 12 次 -105；超出的步数逐步恢复重力。
        fall = max(0, n-self.jump+1-12)
        rise = (105*n-15*fall*(fall+1)/2)/60
        return ledge + 5.5 + rise + 21*sqrt(2)

    def accepts(self, y, x=192+2/3):
        return self.projected_x(x) >= 324.5 and y < self.max_y()

    def apply(self, approach, suffix):
        """给到第一块最后一帧（未出梦），接第二块出梦帧开始的后文。"""
        flat = self.flat + 3 + 1 + 11
        return (tuple(approach) + ("RJ",)*(3+self.jump) + ("RK",)*(self.steps-self.jump+1)
                + ("RUX",)*15 + ("RC",)*flat + tuple(suffix))


def links():
    for jump, steps in product(range(1, 7), range(10, 19)):
        yield Link(steps, jump)


def approaches():
    """基于已知新结构扩展，不使用提交文件。第一块仍以 t29 进入、t51 离开为目标。"""
    for dash in range(9, 15):
        for hold in range(1, dash):
            yield (dash, hold), (("RJ",)*hold + ("R",)*(dash-1-hold)
                                 + ("RUX",)*15 + ("RC",)*(56-15-dash+1))
