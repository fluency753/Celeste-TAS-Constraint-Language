"""首次外行程的时间投影。输入是玩家更新后的整数碰撞箱，不读机关内部进度。

适用条件和反例见 results/verify/zip_phase.md（对模拟器逐帧核对过）。要点：
- "哪一次更新算碰到"在核对过的 1,086 组里全部相同。
- position() 是理想式，在坐标很大的地方（核对到的是横坐标七万多的一块）会有一帧差 1 像素；
  track() 按单精度一步步累加，核对过的 319 次触发全部逐帧相同。
- 更新数只数机关真的更新了的那些帧：冻结帧不算；慢动作下等待和行程都按时间走，不适用。
"""

from dataclasses import dataclass
from functools import cached_property
from math import cos, pi

from .float32 import DT as FLOAT_DT, f32


@dataclass(frozen=True)
class Rider:
    """单人、普通重力。side 为本次实际侧探方向，不是水平按键。"""
    x: int
    y: int
    height: int
    side: int = 0

    def __post_init__(self):
        if (any(type(v) is not int for v in (self.x, self.y, self.height, self.side))
                or self.height not in (6, 11) or self.side not in (-1, 0, 1)):
            raise ValueError("需要整数碰撞箱和有效的侧探方向")


@dataclass(frozen=True)
class Zip:
    x: int
    y: int
    width: int
    height: int
    target_x: int
    target_y: int

    def __post_init__(self):
        if (any(type(v) is not int for v in (self.x, self.y, self.width, self.height,
                                             self.target_x, self.target_y))
                or min(self.width, self.height) <= 0 or self.target == self.start):
            raise ValueError("需要整数坐标、正尺寸和非零行程")

    @property
    def start(self):
        return self.x, self.y

    @property
    def target(self):
        return self.target_x, self.target_y

    def touches(self, rider: Rider):
        """只在原位待机时使用。侧探优先，否则向下试一像素。"""
        x = rider.x + rider.side
        y = rider.y + (rider.side == 0)
        return (x+4 > self.x and x-4 < self.x+self.width
                and y > self.y and y-rider.height < self.y+self.height)

    def position(self, age):
        """age 是触发之后实际执行的机关更新数。只到第一次抵达，不含返程。"""
        if type(age) is not int or not 0 <= age <= 37:
            raise ValueError("只支持触发更新至首次到达")
        if age <= 7:
            return self.start
        if age == 37:
            return self.target
        fraction = 1 - cos((age-7)*pi/60)
        return tuple(a+round((b-a)*fraction) for a, b in zip(self.start, self.target))

    @cached_property
    def _track(self):
        out = [self.start] * 8
        at, pos, counter = 0.0, [self.x, self.y], [0.0, 0.0]
        step = f32(2.0 * FLOAT_DT)
        quarter = f32(pi / 2)
        for _ in range(8, 38):
            at = min(1.0, f32(at + step))
            percent = f32(f32(-f32(cos(f32(quarter * at)))) + 1.0)
            for i, (a, b) in enumerate(zip(self.start, self.target)):
                to = f32(a + f32(f32(b - a) * percent))
                counter[i] = f32(counter[i] + f32(to - pos[i] - counter[i]))
                move = round(counter[i])              # 恰好一半时取偶数，取的是"这一步要走几像素"
                counter[i] = f32(counter[i] - move)
                pos[i] += move
            out.append(tuple(pos))
        return tuple(out)

    def track(self, age):
        """和 position() 同样的问题，按单精度一步步累加。

        和理想式的区别：坐标大到单精度只剩 1/128 像素的分辨率时，目标值会正好落在半像素上，
        这时往哪边取整要看上一步停在哪。核对到的例子：从 73704 到 73848 的块，第 19 次更新
        理想式给 73732，游戏里是 73731。
        """
        if type(age) is not int or not 0 <= age <= 37:
            raise ValueError("只支持触发更新至首次到达")
        return self._track[age]

    def delay(self, pixels=1):
        """按单精度首程表反查至少一轴移动 pixels 像素的更新数。域内不可达返回 None。"""
        if type(pixels) is not int or pixels < 1:
            raise ValueError("需要正整数位移")
        for age in range(8, 38):
            x, y = self.track(age)
            if max(abs(x-self.x), abs(y-self.y)) >= pixels:
                return age
        return None

    def trigger_by(self, update, pixels=1):
        """在指定机关更新前（含）走足位移，最迟哪次更新触发？负值表示要提前准备。"""
        if type(update) is not int:
            raise ValueError("需要整数更新号")
        delay = self.delay(pixels)
        return None if delay is None else update-delay


@dataclass(frozen=True)
class Activation:
    trigger: int
    progress: int
    movement: int
    arrival: int


def forecast(block: Zip, players):
    """从待机首步起，每次机关更新给一个 Rider，跳过冻结。未知样本不能当作没碰到。

    返回 None 表示已给前缀内没有触发，不表示后面不触发。事件坐标均为一基机关更新号。
    """
    for update, player in enumerate(players, 1):
        if not isinstance(player, Rider):
            raise ValueError("机关更新缺少可判定的玩家碰撞箱")
        if block.touches(player):
            return Activation(update, update+8, update+block.delay(), update+37)
    return None
