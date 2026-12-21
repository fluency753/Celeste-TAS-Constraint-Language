"""从历史前后稿提取局部改动的形状。只用于建库和事后诊断，不能用于盲题选点。"""

from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher
from itertools import groupby


@dataclass(frozen=True)
class Change:
    """共同首尾之间的改动。left 从零起，右端由各自长度确定。"""

    left: int
    suffix: int
    old_size: int
    new_size: int
    same_runs: bool
    same_dashes: bool
    jump_delta: int
    controls: tuple[str, ...]

    @property
    def saved_inputs(self):
        return self.old_size - self.new_size

    @property
    def family(self):
        if self.same_runs:
            return "时长"
        if self.same_dashes:
            return "保留冲向，改跳数" if self.jump_delta else "保留冲向和跳数"
        return "冲刺变化"


def _events(frames):
    dashes = []
    jumps = 0
    previous = set()
    for key, _ in groupby(frames):
        held = set(key.partition(",")[0])
        pressed = held - previous
        jumps += len(pressed & {"J", "K"})
        dash = pressed & set("XCZV")
        if dash:
            dashes.append((len(dash), frozenset(held & set("LRUD"))))
        previous = held
    return dashes, jumps


def _prefix(a, b):
    return next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))


def describe(old, new):
    """逐帧字符串，数字键顺序需已规范化。逗号后的摇杆信息仅作标记，不推断实际冲向。"""
    old, new = tuple(old), tuple(new)
    if old == new:
        return None
    left = _prefix(old, new)
    suffix = _prefix(old[left:][::-1], new[left:][::-1])
    a, b = old[left:len(old)-suffix], new[left:len(new)-suffix]
    old_runs = [k for k, _ in groupby(old)]
    new_runs = [k for k, _ in groupby(new)]
    old_dashes, old_jumps = _events(old_runs)
    new_dashes, new_jumps = _events(new_runs)
    # 哪些键的逐帧序列变了？相同的按键在整段平移时也可能被标记，不表示因果。
    controls = []
    for label, group in (("方向", "LR"), ("竖向", "UD"), ("跳", "JK"), ("抓", "GH"),
                         ("冲", "XCZV"), ("菜单交互", "SONQ")):
        def project(seq):
            return [tuple(x for x in key.partition(",")[0] if x in group) for key in seq]
        x, y = project(a), project(b)
        if x != y and (any(x) or any(y)):
            controls.append(label)
    if any("," in key for key in (*a, *b)):
        controls.append("摇杆")
    return Change(left, suffix, len(a), len(b), old_runs == new_runs, old_dashes == new_dashes,
                  new_jumps - old_jumps, tuple(controls))


def align(old_names, new_names):
    """返回有序访问下标对。房序不同时不猜重复访问，保留两侧各出现一次的有序锚点。"""
    if old_names == new_names:
        return [(i, i) for i in range(len(old_names))]
    before, after = Counter(old_names), Counter(new_names)
    unique = {name for name, count in before.items() if count == after[name] == 1}
    left = [i for i, name in enumerate(old_names) if name in unique]
    right = [i for i, name in enumerate(new_names) if name in unique]
    matcher = SequenceMatcher(None, [old_names[i] for i in left], [new_names[i] for i in right], autojunk=False)
    return [(left[a+i], right[b+i]) for a, b, size in matcher.get_matching_blocks() for i in range(size)]
