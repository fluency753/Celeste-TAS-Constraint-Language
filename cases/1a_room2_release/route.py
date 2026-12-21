"""从入口、运动顺序和地形构造 1A 第二房的水平窗口。没有读取后稿或指定松键数。"""

from dataclasses import dataclass
from fractions import Fraction as F

from ctcl.constants import value
from ctcl.moments import Band, DRAG, DT, Flight, Linear


@dataclass(frozen=True)
class City:
    # i16 后房内 X，整数位置加移动余量；墙与落台为地图左沿。
    x: F = F(74536341, 2097152)
    vx: F = F(325)
    wall1: int = 112
    wall2: int = 160
    ledge: int = 256
    half_width: int = 4
    reach: int = 3
    diagonal: int = 9
    runout: int = 18

    def flight(self, open_late=False):
        # i17..30；i23 蹲姿二跳，替代这一步的空中减速。
        free = tuple(range(6)) + (tuple(range(7, 14)) if open_late else ())
        jump = value("JumpHBoost") - value("DuckFriction") * DT
        return Flight(self.x, self.vx, 14, free, fixed=((6, jump),))

    def contact(self, name, x, wall):
        edge = wall - self.half_width
        return (Band(name+"够到", x, low=edge-self.reach+F(1, 2)),
                Band(name+"未早撞", x, high=edge+F(1, 2)))

    def window(self, open_late=False, require_ledge=True):
        flight = self.flight(open_late)
        guards = self.contact("第一墙", flight.position, self.wall1)
        # i31 抓跳后撞停，保留横速供下一次斜冲；位置从贴墙处重新算。
        incoming = flight.speed.plus(value("JumpHBoost") - DRAG)
        second = incoming.travel(self.wall1 - self.half_width, self.diagonal)
        guards += self.contact("第二墙", second, self.wall2)
        if require_ledge:
            # i45 增速，恢复前最后一步从静止向右。i49..66 每步全按右。
            residue = value("RunAccel") * value("AirMult") * DT * DT
            start = self.wall2 - self.half_width + residue
            mean = incoming.plus(value("JumpHBoost") - DRAG * (self.runout+1) / 2)
            x = mean.travel(start, self.runout)
            guards += (Band("按时够到右台左沿", x, low=self.ledge-self.half_width+F(1, 2)),)
        return flight.window(*guards)

    def witness(self, room, pattern, open_late=False):
        """保留其他键，包括二跳后的 D 和 J。room 为从本房 i1 起的数字键字符串序列。"""
        free = self.flight(open_late).free
        result = list(room)
        if len(result) < 30 or set(result[22]) != set("RDJ"):
            raise ValueError("第二房输入不足或二跳不符")
        if not open_late and any(set(k) != set("RDJ") for k in result[23:30]):
            raise ValueError("小窗口假设二跳后全按右")
        for i, release in zip(free, pattern, strict=True):
            p = 16 + i
            expected = {"D", "J"} if i > 6 else set()
            if (release not in (0, 1) or len(set(result[p])) != len(result[p])
                    or set(result[p]) - {"R"} != expected):
                raise ValueError("方向位或旧稿窗口不符")
            result[p] = ("" if release else "R") + result[p].replace("R", "")
        return tuple(result)


def report(city=City()):
    lines = ["# 1A 第二房：松键与右台", "",
             "固定 i16 入口、蹲跳、两次抓跳、斜冲步数和后文。仅理想水平模型，未验证碰撞、纵向或实机。", ""]
    for late, ledge in [(False, False), (True, False), (True, True)]:
        query = city.window(late, ledge)
        groups = query.groups()
        lines.append(f"- {'开放二跳后七步' if late else '二跳后全按右'}，"
                     f"{'要求右台' if ledge else '只看两墙'}：{len(groups)} 组，"
                     f"{sum(groups.values())} 种，松键数 {sorted({k for k, w in groups})}。")
    lines += ["", "## 为什么不能更少或更多", ""]
    query = city.window(False, False)
    counts = {k for k, w in query.groups()}
    if counts:
        for n in (min(counts)-1, max(counts)+1):
            if 0 <= n <= len(query.weights):
                check = query.check(Band(f"松 {n} 次", Linear(0, count=1), n, n+1))
                lines.append(f"- {check.status}：{check.reason or '、'.join(check.conflict)}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
