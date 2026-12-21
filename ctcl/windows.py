"""按旧稿提案，分别验证本房事件和整章后文。无模拟器依赖。"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Protocol

from .retime import Edit, Retime


@dataclass(frozen=True)
class Exit:
    """从同一入口开始，首次出房的目标、消耗的输入和截至该帧的章节计时帧。"""

    room: str
    inputs: int
    clock: int

    def __post_init__(self):
        if not self.room or type(self.inputs) is not int or self.inputs < 1:
            raise ValueError("出口需要目标房和正输入数")
        if type(self.clock) is not int or self.clock < 0:
            raise ValueError("计时帧必须为非负整数")


@dataclass(frozen=True)
class Trial:
    """无出口可表示首死或输入用完；模拟器不支持、超时等必须另填 unknown。"""

    exit: Exit | None
    unknown: str = ""


@dataclass(frozen=True)
class Finish:
    """原前缀和原后文，从章首重放。只有同终点零死才填 clock，失败填 None。"""

    exit: Exit | None
    clock: int | None
    unknown: str = ""

    def __post_init__(self):
        if self.clock is not None and (type(self.clock) is not int or self.exit is None
                                       or self.clock < self.exit.clock):
            raise ValueError("章末计时必须是整数且不能早于出房")


class Replay(Protocol):
    def local(self, variants: list[tuple[str, ...]]) -> list[Trial]:
        """从固定入口，按传入顺序返回每个候选的首个出口。"""
        ...

    def chapter(self, variant: tuple[str, ...]) -> Finish:
        """用 variant 替换本次访问的输入，从章首重放并复核该次出口。"""
        ...


@dataclass(frozen=True)
class Result:
    edit: Edit
    local: Trial
    chapter: Finish | None
    baseline: int

    @property
    def status(self):
        if self.local.unknown:
            return "未知"
        if self.chapter is None:
            return "未过局部条件"
        if self.chapter.unknown or self.chapter.exit != self.local.exit:
            return "未知"
        if self.chapter.clock is None or self.chapter.clock >= self.baseline:
            return "未兑现"
        return "章末提前"


def measure(frames, query: Retime, replay: Replay, control: Finish):
    """一房一次访问。只给同出口、恰好用完、计时也提前的候选章首复验机会。"""
    frames = tuple(frames)
    if (control.unknown or control.clock is None or control.exit is None
            or control.exit.inputs != len(frames)):
        raise ValueError("需要章首成功且止于首个出口的原稿窗口")
    if list(replay.local([frames])) != [Trial(control.exit)]:
        raise ValueError("入口对照未复现原稿出口")
    edits = list(query.proposals(frames))
    variants = [edit.apply(frames) for edit in edits]
    if not variants:
        return []
    trials = list(replay.local(variants))
    if len(trials) != len(variants):
        raise ValueError("模拟器返回数与候选数不同")
    results = []
    for edit, variant, trial in zip(edits, variants, trials, strict=True):
        hit = trial.exit
        chapter = None
        if (not trial.unknown and hit and hit.room == control.exit.room
                and hit.inputs == len(variant) and hit.clock < control.exit.clock):
            chapter = replay.chapter(variant)
        results.append(Result(edit, trial, chapter, control.clock))
    return results


LOCKS = {
    "准备段不加长": lambda e: e.delay == 0,
    "冲刺段不加长": lambda e: e.extend == 0,
}


def relaxations(results, locks: Mapping[str, Callable[[Edit], bool]] = LOCKS):
    """只在有章末见证的提案中求包含极小的解锁集。空字典表示没有见证。"""
    witnesses = {}
    for result in results:
        if result.status == "章末提前":
            violated = frozenset(name for name, rule in locks.items() if not rule(result.edit))
            witnesses.setdefault(violated, []).append(result.edit)
    return {key: edits for key, edits in witnesses.items() if not any(k < key for k in witnesses)}


def card(title, source, query, control, results):
    """渲染一份固定版本的窗口报告。未进入章首复验的不能写成无解。"""
    results = list(results)
    lines = [
        f"## {title}", "",
        f"原稿：{source}。出口 `{control.exit.room}`，房内输入 {control.exit.inputs}，"
        f"出房章时 {control.exit.clock}，章末 {control.clock}。", "",
        f"固定入口和后文。冲前最多挪 {query.max_advance} 输入，准备段末回看 {query.lookback} 输入，"
        f"净减 {query.save} 输入。下表坐标为原稿房内输入，从 1 起。", "",
        ("不限跨越事件。" if query.cross is None else
         f"只测准备段末与目标冲刺之间包含以下旧稿坐标之一的改法：{[i+1 for i in query.cross]}。"), "",
        "只列进入章首复验或结果未知的提案。未过局部条件不代表无法换后文。", "",
        "| 冲刺键起点 | 准备段末 | 加准备 / 减冲前 / 加冲刺 | 出房章时 | 章末 | 判定 |",
        "|---:|---:|---|---:|---:|---|",
    ]
    counts = {s: 0 for s in ("未过局部条件", "未知", "未兑现", "章末提前")}
    for result in results:
        e = result.edit
        counts[result.status] += 1
        if result.status == "未过局部条件":
            continue
        before = e.before + 1 if e.before is not None else "-"
        hit = result.local.exit
        final = result.chapter.clock if result.chapter and result.chapter.clock is not None else "-"
        lines.append(f"| {e.dash+1} | {before} | {e.delay} / {e.advance} / {e.extend} "
                     f"| {hit.clock if hit else '-'} | {final} | {result.status} |")
    lines.extend(["", "；".join(f"{s} {n}" for s, n in counts.items()) + "。", ""])
    for names, edits in relaxations(results).items():
        unlock = "、".join(sorted(names)) or "不必解锁"
        lines.append(f"已验证提案中的极小解锁集：{unlock}（{len(edits)} 个见证）。")
    lines.extend(["仅限所测输入域和模拟版本，不是全房下界或实机成绩。", ""])
    return "\n".join(lines)
