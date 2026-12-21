"""固定输入骨架，把时间从冲前移到准备动作或冲刺段。只生成提案，不预测章节计时。"""

from dataclasses import dataclass
from itertools import groupby

DASH = frozenset("XCZV")
JUMP = frozenset("JK")
PREP = DASH | JUMP | set("GH")
MENU = frozenset("SON")
AXES = frozenset("LRUD")
BUTTONS = PREP | AXES | MENU


def _check(keys):
    if not isinstance(keys, str) or set(keys) - BUTTONS or len(set(keys)) != len(keys):
        raise ValueError(f"需要逐帧数字键（例如 'RJ' 或 ''），不支持 {keys!r}")
    if {"L", "R"} <= set(keys) or {"U", "D"} <= set(keys):
        raise ValueError("不支持相反方向同时按下")


def skeleton(frames):
    """输入代理，不声称实际触发了同一批动作。保留绑定、同时按下及菜单键。"""
    result = []
    prev = set()
    for keys in frames:
        _check(keys)
        held = set(keys)
        edges = (held - prev) & (DASH | JUMP)
        if edges or held & MENU:
            aim = held & AXES if edges & DASH else set()
            result.append((frozenset(edges), frozenset(aim), frozenset(held & MENU)))
        prev = held
    return tuple(result)


@dataclass(frozen=True)
class Edit:
    """两个旧稿坐标和三个时长变化。坐标是零基输入下标；before 是准备段末帧。"""

    before: int | None
    dash: int
    advance: int
    delay: int
    extend: int

    @property
    def saved_inputs(self):
        return self.advance - self.delay - self.extend

    @property
    def family(self):
        if self.delay and self.extend:
            return "联动"
        if self.delay or self.extend:
            return "两处"
        return "单删"

    def apply(self, frames):
        """仅对生成本提案的原输入使用。冻结、菜单和转场仍是输入。"""
        a = self.dash - self.advance
        if not (0 <= a < self.dash < len(frames)) or min(self.delay, self.extend) < 0:
            raise ValueError("无效的冲前窗口")
        if not (set(frames[self.dash]) - set(frames[self.dash-1])) & DASH:
            raise ValueError("原稿坐标不是冲刺键按下点")
        if any(k != frames[a] for k in frames[a:self.dash]):
            raise ValueError("不能跨过冲前输入段")
        if self.delay:
            if self.before is None or not 0 <= self.before < a:
                raise ValueError("准备动作与被删输入重叠")
            p = self.before + 1
            prefix = frames[:p] + frames[p-1:p] * self.delay + frames[p:a]
        else:
            prefix = frames[:a]
        return prefix + frames[self.dash:self.dash+1] * self.extend + frames[self.dash:]


@dataclass(frozen=True)
class Retime:
    """只使用旧稿。固定目标输入差，最后一个变量由守恒式消去。"""

    save: int = 1
    max_advance: int = 4
    lookback: int = 64
    cross: tuple[int, ...] | None = None

    def __post_init__(self):
        if not all(type(x) is int for x in (self.save, self.max_advance, self.lookback)):
            raise ValueError("窗口以整数输入帧计")
        if not 1 <= self.save <= self.max_advance or self.lookback < 1:
            raise ValueError("需要 1 <= save <= max_advance 且 lookback 为正")
        if self.cross is not None and any(type(i) is not int or i < 0 for i in self.cross):
            raise ValueError("事件坐标必须为非负整数")

    def proposals(self, frames):
        """按房内顺序枚举。只缩短紧邻冲刺前的一段，不能删菜单或改变骨架。"""
        frames = tuple(frames)
        if self.cross is not None and any(i >= len(frames) for i in self.cross):
            raise ValueError("事件坐标超出旧稿")
        original = skeleton(frames)
        runs = []
        offset = 0
        for key, group in groupby(frames):
            runs.append((offset, key))
            offset += sum(1 for _ in group)
        seen = set()
        previous_dash = 0
        for i, (dash, key) in enumerate(runs):
            prev = runs[i-1][1] if i else ""
            if not (set(key) - set(prev)) & DASH:
                continue
            left, previous_dash = previous_dash, i
            if not i or set(prev + key) & MENU:
                continue
            # 不动中间各段。准备动作可以在剧情之前；时钟代价由回放给出。
            prep = []
            for j in range(left, i-1):
                end = runs[j+1][0] - 1
                held = set(runs[j][1])
                if dash - end - 1 > self.lookback or not held & PREP or held & MENU:
                    continue
                if self.cross is None or any(end < t < dash for t in self.cross):
                    prep.append(end)
            width = min(self.max_advance, dash - runs[i-1][0])
            min_delay = 1 if self.cross is not None else 0
            for advance in range(self.save, width + 1):
                for delay in range(min_delay, advance - self.save + 1):
                    extend = advance - self.save - delay
                    for before in (prep if delay else [None]):
                        edit = Edit(before, dash, advance, delay, extend)
                        candidate = edit.apply(frames)
                        if candidate in seen or skeleton(candidate) != original:
                            continue
                        seen.add(candidate)
                        yield edit
