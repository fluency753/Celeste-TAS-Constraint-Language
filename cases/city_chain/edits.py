"""只调整原稿片段的边界。调用方提供原房数字键、不含转场；坐标一基含冻结。"""

from dataclasses import astuple, dataclass
from itertools import product


def _repeat(old, first, last, n):
    piece = old[first-1:last]
    if not piece or any(k != piece[0] for k in piece):
        raise ValueError(f"原稿 i{first}..{last} 不是同键段")
    return piece[:1]*n


RISE = (range(34, 39), range(40, 43), range(9, 12), range(6, 9), range(7, 10))
CARRY = (range(55, 67), range(11, 16), range(1, 4), range(1, 5))


def _check(old, size, anchors, edit, domain):
    if len(old) != size or any(old[i-1] != key for i, key in anchors):
        raise ValueError("请核对 1A 固定版本、访问、键序及转场边界")
    if any(type(x) is not int or x not in allowed for x, allowed in zip(astuple(edit), domain, strict=True)):
        raise ValueError("超出声明的干预域")


@dataclass(frozen=True)
class Rise:
    jump: int
    diagonal: int
    gap: int
    climb: int
    up: int

    def apply(self, room):
        old = tuple(room)
        _check(old, 99, ((36, "RJ"), (41, "RDX"), (58, "LJ"), (68, "UG"), (75, "UV"), (83, "J")), self, RISE)
        return (old[:33] + _repeat(old, 34, 35, self.jump-34)
                + old[35:36] + _repeat(old, 37, 40, self.diagonal-self.jump-1)
                + old[40:59] + _repeat(old, 60, 67, self.gap-2)
                + _repeat(old, 68, 74, self.climb) + _repeat(old, 75, 82, self.up) + old[82:])


def rises():
    for values in product(*RISE):
        yield Rise(*values)


@dataclass(frozen=True)
class Carry:
    last_left: int
    up: int
    wall_hold: int
    corner_hold: int

    def apply(self, room):
        """返回候选，不保证接回。以真实出口截断/补末键，再拼原转场。"""
        old = tuple(room)
        _check(old, 97, ((44, "LJG"), (62, ""), (67, "G"), (68, "UZ"),
                         (81, "RJ"), (82, "R"), (84, "RKG")), self, CARRY)
        post = tuple(k + ("K" if j < self.corner_hold-1 else "") for j, k in enumerate(old[84:]))
        return (old[:43] + _repeat(old, 44, 61, self.last_left-43)
                + _repeat(old, 62, 66, 66-self.last_left) + old[66:67]
                + _repeat(old, 68, 80, self.up) + old[80:81]*self.wall_hold
                + _repeat(old, 82, 83, 3-self.wall_hold) + old[83:84] + post)


def carries():
    for values in product(*CARRY):
        yield Carry(*values)
