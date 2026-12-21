"""固定版本的路线意图：连续分段，显式依赖。不是可行性证明。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Beat:
    name: str
    end: int  # 本房一基输入，含末帧
    tick: int  # 同一帧末的房内计时
    observation: str
    purpose: str
    needs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Visit:
    label: str
    start: int  # 首个可控输入之前的章时
    inputs: int
    ticks: int
    beats: tuple[Beat, ...]


@dataclass(frozen=True)
class Route:
    revision: str
    visits: tuple[Visit, ...]

    def __post_init__(self):
        if not self.revision or not self.visits:
            raise ValueError("需要版本和访问")
        names, labels = set(), set()
        previous = 0
        for visit in self.visits:
            if (not visit.label or visit.label in labels or not visit.beats
                    or type(visit.start) is not int or visit.start < previous
                    or type(visit.inputs) is not int or type(visit.ticks) is not int):
                raise ValueError("访问名需唯一，章时须连续递增且不重置")
            labels.add(visit.label)
            i = t = 0
            for beat in visit.beats:
                if (not beat.name or beat.name in names or not beat.observation or not beat.purpose
                        or not set(beat.needs) <= names):
                    raise ValueError("段名需唯一，依赖只能引用前段，观测和解释都需填写")
                if (type(beat.end) is not int or type(beat.tick) is not int
                        or beat.end <= i or not 0 <= beat.tick-t <= beat.end-i):
                    raise ValueError("分段输入或计时不连续")
                i, t = beat.end, beat.tick
                names.add(beat.name)
            if (i, t) != (visit.inputs, visit.ticks):
                raise ValueError("须覆盖到本房出口")
            previous = visit.start + visit.ticks

    def affected(self, name):
        """上游改动后应复核哪些段。只追踪作者声明的依赖，不推断其他段安全。"""
        changed = {name}
        result = []
        found = False
        for visit in self.visits:
            for beat in visit.beats:
                if beat.name == name:
                    found = True
                if changed.intersection(beat.needs):
                    changed.add(beat.name)
                    result.append(beat.name)
        if not found:
            raise KeyError(name)
        return tuple(result)

    def upstream(self, name):
        """沿用途逆查要回看的段，按先后次序返回，不包含自身。"""
        beats = [b for v in self.visits for b in v.beats]
        required = {name}
        for beat in reversed(beats):
            if beat.name in required:
                required.update(beat.needs)
        if not any(b.name == name for b in beats):
            raise KeyError(name)
        return tuple(b.name for b in beats if b.name in required and b.name != name)

    def focus(self, name):
        """先列直接读写关系，保留更远的链供回退。"""
        beats = [b for v in self.visits for b in v.beats]
        current = {b.name: b for b in beats}[name]
        next_steps = [b.name for b in beats if name in b.needs]
        return "\n".join((
            f"{name}：{current.observation}",
            f"用途假设：{current.purpose}",
            "先回看：" + ("、".join(current.needs) or "入口"),
            "先复核：" + ("、".join(next_steps) or "后文"),
            "完整上游：" + "、".join(self.upstream(name)),
            "完整下游：" + "、".join(self.affected(name)),
        ))

    def markdown(self, *, prose=False):
        lines = [f"版本：{self.revision}", ""]
        for v in self.visits:
            lines += [f"## {v.label} · 起始章时 {v.start}，{v.inputs} 输入 / {v.ticks} 计时", ""]
            if not prose:
                lines += ["| 段 | 输入 / 末计时 | 观测 | 用途假设 | 回看 |", "|---|---|---|---|---|"]
            start = 1
            for b in v.beats:
                at = f"i{start}–{b.end} / t{b.tick}"
                needs = "、".join(b.needs) or "入口"
                if prose:
                    lines += [f"**{b.name}**（{at}）。{b.observation}。用途假设：{b.purpose}。回看：{needs}。", ""]
                else:
                    cells = (b.name, at, b.observation, b.purpose, needs)
                    lines.append("| " + " | ".join(x.replace("|", "\\|").replace("\n", " ") for x in cells) + " |")
                start = b.end + 1
            lines.append("")
        return "\n".join(lines)


@dataclass(frozen=True)
class Lag:
    """两个实际事件的计时差；时间必须在同一条计时轴上。缺失不是冲突。"""
    start: str
    end: str
    low: int
    high: int  # 闭区间

    def __post_init__(self):
        if (not self.start or not self.end or self.start == self.end
                or type(self.low) is not int or type(self.high) is not int or self.low > self.high):
            raise ValueError("需要两个不同事件和有序整数界")

    def check(self, times):
        a, b = times.get(self.start), times.get(self.end)
        if a is None or b is None:
            return None
        if type(a) is not int or type(b) is not int:
            raise ValueError("使用整数计时帧")
        return self.low <= b-a <= self.high

    def starts_for(self, deadline):
        """给定下游时刻，反求上游事件的所有候选时刻。"""
        if type(deadline) is not int:
            raise ValueError("使用整数计时帧")
        return range(deadline-self.high, deadline-self.low+1)
