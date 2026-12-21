"""高速段的水平投影。理想常数、固定更新顺序；不声称模拟了接触或隐藏状态。"""

from dataclasses import dataclass
from fractions import Fraction
from functools import cached_property

from .constants import value


DT = Fraction(1, 60)
DRAG = value("RunReduce") * value("AirMult") * DT
LOSS = value("RunAccel") * value("AirMult") * DT - DRAG


@dataclass(frozen=True)
class Linear:
    """base + count*k + weight*w。k 为松键数，w 为累计影响的移动次数。"""

    base: Fraction
    count: Fraction = Fraction(0)
    weight: Fraction = Fraction(0)

    def at(self, k, w):
        return self.base + self.count * k + self.weight * w

    def plus(self, delta):
        return Linear(self.base + delta, self.count, self.weight)

    def travel(self, start, steps):
        """以本式为速度，匀速走 steps 次。"""
        scale = steps * DT
        return Linear(start + self.base * scale, self.count * scale, self.weight * scale)


@dataclass(frozen=True)
class Band:
    """具名半开区间 [low, high)，None 表示该侧不限。"""

    name: str
    expr: Linear
    low: Fraction | None = None
    high: Fraction | None = None

    def __post_init__(self):
        if not self.name or (self.low is None and self.high is None):
            raise ValueError("需要名字和至少一个界")
        for x in (self.low, self.high, self.expr.base, self.expr.count, self.expr.weight):
            if x is not None and type(x) not in (int, Fraction):
                raise ValueError("请显式使用整数或 Fraction，不隐式舍入浮点数")

    def accepts(self, k, w):
        v = self.expr.at(k, w)
        return (self.low is None or self.low <= v) and (self.high is None or v < self.high)


def correct_right(x: Linear, clear: int, max_pixels: int):
    """假设向右脱离单一墙角，修正整数坐标、保留余量。是否能触发必须另验。"""
    if type(clear) is not int or type(max_pixels) is not int or max_pixels < 0:
        raise ValueError("需要整数边界和非负修正上限")
    half = Fraction(1, 2)
    for pixels in range(max_pixels+1):
        cell = clear - pixels
        yield pixels, Band(f"向右修正 {pixels} px", x, cell-half, cell+half if pixels else None)


@dataclass(frozen=True)
class Flight:
    """朝前投影为正。只在普通高速移动更新上开放松键，固定动作可另给速度增量。"""

    x: Fraction
    vx: Fraction
    steps: int
    free: tuple[int, ...]
    fixed: tuple[tuple[int, Fraction], ...] = ()
    release_limit: int | None = None

    def __post_init__(self):
        fixed = dict(self.fixed)
        if type(self.steps) is not int or not 1 <= self.steps <= 30:
            raise ValueError("需要 1..30 个移动更新")
        if tuple(sorted(set(self.free))) != self.free or len(fixed) != len(self.fixed):
            raise ValueError("松键位置须严格递增，固定更新不得重复")
        if any(type(i) is not int or not 0 <= i < self.steps for i in (*self.free, *fixed)):
            raise ValueError("更新下标越界")
        if set(self.free) & fixed.keys():
            raise ValueError("同一步不能既指定增量又开放方向")
        if any(type(x) not in (int, Fraction) for x in (self.x, self.vx, *fixed.values())):
            raise ValueError("入口和固定增量请使用整数或 Fraction")
        limit = self.release_limit
        if limit is not None and (type(limit) is not int or not 0 <= limit <= len(self.free)):
            raise ValueError("松键次数上限不在选择域内")
        # 最早把松键额度用完，给出各前缀的最小速度；不在域内高速时拒绝使用闭式。
        earliest = self.free[:limit]
        v = self.vx
        for i in range(self.steps):
            delta = fixed.get(i, -DRAG - (LOSS if i in earliest else 0))
            if min(v, v + delta) <= value("MaxRun"):
                raise ValueError("部分按法会离开高速段，须拆段或回放")
            v += delta

    @property
    def weights(self):
        return tuple(self.steps - i for i in self.free)

    def window(self, *guards: Band):
        if self.release_limit is not None:
            guards += (Band("高速段松键额度", Linear(0, count=1), high=self.release_limit+1),)
        return Window(self.weights, guards)

    def displacement_change(self, original):
        """相对原按法的水平位移变化。跨后续自由段沿用差分前，另行约束末速。"""
        original = tuple(original)
        if len(original) != len(self.free) or any(b not in (0, 1) for b in original):
            raise ValueError("原按法必须与自由位一一对应")
        k = sum(original)
        if self.release_limit is not None and k > self.release_limit:
            raise ValueError("原按法在高速额度外")
        w = sum(b * n for b, n in zip(original, self.weights))
        return self.position.plus(-self.position.at(k, w))

    @property
    def speed(self):
        delta = sum(d + DRAG for _, d in self.fixed)
        return Linear(self.vx - self.steps * DRAG + delta, count=-LOSS)

    @property
    def position(self):
        n = self.steps
        extra = sum((n-i) * (d + DRAG) for i, d in self.fixed)
        distance = (n * self.vx - DRAG * n * (n+1) / 2 + extra) * DT
        return Linear(self.x + distance, weight=-LOSS * DT)


@dataclass(frozen=True)
class Check:
    status: str
    conflict: tuple[str, ...] = ()
    reason: str = ""


@dataclass(frozen=True)
class Window:
    """一组共享松键变量的约束。全程保留同组不同输入，不能按理想末状态合并回放。"""

    weights: tuple[int, ...]
    guards: tuple[Band, ...]

    def __post_init__(self):
        if len(self.weights) > 30 or any(type(w) is not int or not 1 <= w <= 30 for w in self.weights):
            raise ValueError("最多 30 个选择，权重范围 1..30")
        if len({g.name for g in self.guards}) != len(self.guards):
            raise ValueError("条件重名")

    @cached_property
    def _prefixes(self):
        # 每个前缀只给可达的 (k,w) 计数，包含固定更新造成的权重缺口。
        layers = [{(0, 0): 1}]
        for weight in self.weights:
            layer = layers[-1].copy()
            for (k, w), count in layers[-1].items():
                key = (k+1, w+weight)
                layer[key] = layer.get(key, 0) + count
            layers.append(layer)
        return layers

    def groups(self):
        """返回满足全部条件的 (k,w) 及其按法数，不展开按键。"""
        return {key: n for key, n in self._prefixes[-1].items()
                if all(g.accepts(*key) for g in self.guards)}

    def patterns(self):
        """只还原命中组；各位按 free 顺序，1 松键，0 按前进。"""
        def expand(i, k, w):
            if i == 0:
                yield ()
                return
            for release in (0, 1):
                prev = k-release, w-release*self.weights[i-1]
                if prev in self._prefixes[i-1]:
                    for prefix in expand(i-1, *prev):
                        yield prefix + (release,)
        for k, w in sorted(self.groups()):
            yield from expand(len(self.weights), k, w)

    def nearest(self, original, cost):
        """先最少改键，再最小化 cost(k,w)，最后按位串字典序。无需展开全部同组输入。"""
        original = tuple(original)
        if len(original) != len(self.weights) or any(bit not in (0, 1) for bit in original):
            raise ValueError("原按法必须与自由位一一对应")
        best = {(0, 0): (0, ())}
        for weight, old in zip(self.weights, original):
            layer = {}
            for (k, w), (distance, prefix) in best.items():
                for bit in (0, 1):
                    state = k+bit, w+weight*bit
                    proposal = distance + (old != bit), prefix + (bit,)
                    if state not in layer or proposal < layer[state]:
                        layer[state] = proposal
            best = layer
        candidates = ((best[key][0], cost(*key), best[key][1]) for key in self.groups())
        winner = min(candidates, default=None)
        return None if winner is None else winner[2]

    def check(self, *extra: Band, timeout_ms=2000):
        """Z3 独立编码每个松键选择；无解时按删除法缩至包含极小。限时按单次 check 计。"""
        import z3

        if type(timeout_ms) is not int or timeout_ms <= 0:
            raise ValueError("需要正整数毫秒")
        guards = Window(self.weights, self.guards + extra).guards
        solver = z3.Solver()
        solver.set(timeout=timeout_ms)
        bits = [z3.If(z3.FreshBool(), 1, 0) for _ in self.weights]
        k = sum(bits, z3.IntVal(0))
        w = sum((b * n for b, n in zip(bits, self.weights)), z3.IntVal(0))
        flags = {}
        for g in guards:
            flag = z3.FreshBool()
            flags[g.name] = flag
            x = g.expr
            v = z3.RealVal(x.base) + z3.RealVal(x.count) * k + z3.RealVal(x.weight) * w
            if g.low is not None:
                solver.add(z3.Implies(flag, v >= z3.RealVal(g.low)))
            if g.high is not None:
                solver.add(z3.Implies(flag, v < z3.RealVal(g.high)))
        active = list(flags)
        status = solver.check(*flags.values())
        if status == z3.sat:
            return Check("sat")
        if status == z3.unknown:
            return Check("unknown", reason=solver.reason_unknown())
        for name in flags:
            rest = [n for n in active if n != name]
            status = solver.check(*(flags[n] for n in rest))
            if status == z3.unknown:
                return Check("unknown", reason=solver.reason_unknown())
            if status == z3.unsat:
                active = rest
        return Check("unsat", tuple(active))
