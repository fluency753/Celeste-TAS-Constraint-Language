"""首次外行程的时间投影。输入是玩家更新后的整数碰撞箱，不读机关内部进度。"""

from dataclasses import dataclass
from math import cos, pi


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

    def delay(self, pixels=1):
        """至少有一轴离开原位 pixels 像素所需的更新数。域内不可达返回 None。"""
        if type(pixels) is not int or pixels < 1:
            raise ValueError("需要正整数位移")
        for age in range(8, 38):
            x, y = self.position(age)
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
