"""固定前缀的跨房对照。直接从章首复验，不要求首房领先或重归原状态。"""

from dataclasses import dataclass
from typing import Protocol

from .windows import Exit


@dataclass(frozen=True)
class Receipt:
    """指定起点后的有序出口。inputs 自起点累计，clock 是同一章的绝对计时。"""
    exits: tuple[Exit, ...]
    outcome: str
    clock: int | None = None
    reason: str = ""

    def __post_init__(self):
        if self.outcome not in ("complete", "death", "exhausted", "unknown"):
            raise ValueError("未知回放状态")
        if self.outcome == "unknown" and not self.reason:
            raise ValueError("记录不支持或未完成的原因")
        if self.outcome == "complete":
            if type(self.clock) is not int or self.clock < 0:
                raise ValueError("需要章末计时")
        elif self.clock is not None:
            raise ValueError("失败时不能把停止时刻当章末计时")
        for a, b in zip(self.exits, self.exits[1:]):
            if b.inputs <= a.inputs or b.clock < a.clock:
                raise ValueError("出口必须按累计输入和时钟排序")
        if self.clock is not None and self.exits and self.clock < self.exits[-1].clock:
            raise ValueError("章末不能早于出口")


class Replay(Protocol):
    def __call__(self, replacement: tuple[str, ...]) -> Receipt:
        """调用方从章首运行，核对真实入口、目标终点、零死、同类别和时钟；异常写 unknown。"""
        ...


@dataclass(frozen=True)
class Comparison:
    trial: Receipt
    shared_gains: tuple[int, ...]
    chapter_gain: int | None


def evaluate(control: Receipt, original, variants, replay: Replay):
    """同一前后文，每份提案都重放。仅比较顺序相同的出口前缀；异路仍按章末判分。"""
    if control.outcome != "complete" or not control.exits or replay(tuple(original)) != control:
        raise ValueError("原稿完整回放未复现")
    for variant in variants:
        trial = replay(tuple(variant))
        shared = []
        if trial.outcome != "unknown":
            for old, new in zip(control.exits, trial.exits):
                if old.room != new.room:
                    break
                shared.append(old.clock-new.clock)
        gain = control.clock-trial.clock if trial.outcome == "complete" else None
        yield Comparison(trial, tuple(shared), gain)
