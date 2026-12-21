"""把两个起跳前的时间互换，再向下一个冲刺要一帧。只对旧稿生成输入。"""

from dataclasses import dataclass

from .retime import DASH, JUMP, MENU, skeleton


def _width(keys, i):
    """按下点之前同一输入的连续长度；不能吃进上一个动作。"""
    j = i
    while j and keys[j-1] == keys[i-1]:
        j -= 1
    return i - j


@dataclass(frozen=True)
class Relay:
    first: int
    second: int
    dash: int
    transfer: int
    save: int

    def apply(self, frames):
        """按下点为原稿零基下标。推迟第一跳，第二跳不动，最后把冲刺键提前。"""
        a, b, c = self.first, self.second, self.dash
        d, n = self.transfer, self.save
        if not 0 < a < b < c < len(frames) or d < 0 or n < 0:
            raise ValueError("需要有序的跳、跳、冲和非负时长")
        if b - d <= a or c - n <= b or d > _width(frames, b) or n > _width(frames, c):
            raise ValueError("调时跨段或吞掉前一个动作")
        return (frames[:a] + frames[a-1:a] * d + frames[a:b-d] + frames[b:c-n] + frames[c:])


def relays(frames, *, max_transfer=3, save=1, max_gap=96):
    """相邻两次跳键按下及第二次之后的首个冲刺键按下；允许中间有其他冲刺。

    transfer=0 是单删对照，save=0 可单独观察上游调时。返回具体输入去重后的提案。
    """
    if any(type(n) is not int or n < 0 for n in (max_transfer, save, max_gap)):
        raise ValueError("时长和回看距离必须为非负整数")
    keys = tuple(frames)
    original = skeleton(keys)
    jumps, dashes = [], []
    for i in range(1, len(keys)):
        rising = set(keys[i]) - set(keys[i-1])
        if rising & JUMP:
            jumps.append(i)
        if rising & DASH:
            dashes.append(i)
    seen = set()
    for a, b in zip(jumps, jumps[1:]):
        c = next((i for i in dashes if i > b), None)
        if c is None or c-a > max_gap or any(set(k) & MENU for k in keys[a-1:c+1]):
            continue
        if save >= c-b or save > _width(keys, c):
            continue
        for d in range(min(max_transfer, _width(keys, b), b-a-1) + 1):
            edit = Relay(a, b, c, d, save)
            candidate = edit.apply(keys)
            if candidate not in seen and skeleton(candidate) == original:
                seen.add(candidate)
                yield edit
