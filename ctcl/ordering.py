"""只改变试跑顺序；不把意图解释成硬界。各房内部的队列由调用方给定。"""

from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class Proposal:
    visit: int
    at: int
    kind: str
    keys: tuple[str, ...]

    def __post_init__(self):
        if type(self.visit) is not int or self.visit < 0 or type(self.at) is not int or self.at < 1:
            raise ValueError("访问从 0、原输入坐标从 1 起算")
        if not self.kind or not self.keys:
            raise ValueError("缺少类型或完整候选")


@dataclass(frozen=True)
class Focus:
    visit: int
    first: int
    last: int

    def __post_init__(self):
        if (any(type(x) is not int for x in (self.visit, self.first, self.last))
                or self.visit < 0 or self.first < 1 or self.first > self.last):
            raise ValueError("需要有序的原输入闭区间")

    def matches(self, proposal):
        return self.visit == proposal.visit and self.first <= proposal.at <= self.last


def rotate(groups):
    """每轮每个非空队列一个，保持各队列内部顺序。"""
    queue = deque(iter(group) for group in groups)
    while queue:
        current = queue.popleft()
        try:
            item = next(current)
        except StopIteration:
            continue
        yield item
        queue.append(current)


def schedule(proposals, focus=()):
    """逐房轮转。给出优先区时，优先区与其余候选交替；重叠归首个区，去重后不丢候选。"""
    focus = tuple(focus)
    priority = [[] for _ in focus]
    other = {}
    seen = set()
    for p in proposals:
        key = (p.visit, p.keys)
        if key in seen:
            continue
        seen.add(key)
        for rule, group in zip(focus, priority):
            if rule.matches(p):
                group.append(p)
                break
        else:
            other.setdefault(p.visit, []).append(p)
    yield from rotate((rotate(priority), rotate(other.values())))
