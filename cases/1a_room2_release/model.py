"""1A 第二房："起手六帧里必须松两帧右，恰好 15 种按法"。

这是整个方向的第一个最小例子，用来检验"求解器这一环"：
    - 能不能数出全部可行按法；
    - 无解时能不能说出是哪个条件在卡。

它**不**检验物理。336、108.5917、105.5、910/3、970/3 这几个数是 SheKong 手工
从轨迹和地图里读出来、算出来的，地图坐标没有对地图核过。所以这个模型和真实
游戏的关系目前是"只是声称"（见 spec/confidence.md）。

模型：
    r1..r6   起手第 1..6 帧是否松开右
    k        松右的帧数
    w        各次松右影响到的后续移动次数之和（第 j 帧松，影响 15-j 次）
    V = 336 - 13/2 * k                第一墙抓跳后的横速
    X = 108.5917 - 13/2 * w / 60      第一墙前的横坐标
条件：
    A  V >= 910/3    第二墙：九次移动后要够得着（速度下限）
    B  V <  970/3    第二墙：不能提前撞墙（速度上限）
    C  X >= 105.5    第一墙：位置要够得着
"""

from fractions import Fraction
from itertools import product

N = 6
V0 = Fraction(336)
X0 = Fraction("108.5917")
LOSS = Fraction(13, 2)           # 每松一帧右多损失的横速
V_MIN = Fraction(910, 3)
V_MAX = Fraction(970, 3)
X_MIN = Fraction("105.5")

CONDITIONS = {
    "A_第二墙速度下限": lambda V, X: V >= V_MIN,
    "B_第二墙速度上限": lambda V, X: V < V_MAX,
    "C_第一墙位置": lambda V, X: X >= X_MIN,
}


def outcome(pattern):
    """pattern 是 6 个布尔值。返回 (k, w, V, X)。"""
    k = sum(pattern)
    w = sum(15 - j for j, released in enumerate(pattern, start=1) if released)
    return k, w, V0 - LOSS * k, X0 - LOSS * w / 60


def enumerate_plain():
    """不用求解器，64 种直接算。返回 [(pattern, X)]。"""
    found = []
    for pattern in product([False, True], repeat=N):
        _, _, V, X = outcome(pattern)
        if all(cond(V, X) for cond in CONDITIONS.values()):
            found.append((pattern, X))
    return found


def blockers_plain(k_wanted):
    """松 k_wanted 帧的所有按法里，每个条件挡掉了多少种。"""
    patterns = [p for p in product([False, True], repeat=N) if sum(p) == k_wanted]
    blocked = {name: 0 for name in CONDITIONS}
    for p in patterns:
        _, _, V, X = outcome(p)
        for name, cond in CONDITIONS.items():
            if not cond(V, X):
                blocked[name] += 1
    return len(patterns), blocked


# ---------- Z3 版 ----------

def _z3_model():
    from z3 import Bools, If, Real, RealVal, Sum

    r = Bools(" ".join(f"r{j}" for j in range(1, N + 1)))
    k = Sum([If(b, 1, 0) for b in r])
    w = Sum([If(b, 15 - j, 0) for j, b in enumerate(r, start=1)])
    V, X = Real("V"), Real("X")
    base = [
        V == 336 - RealVal("13/2") * k,
        X == RealVal("108.5917") - RealVal("13/2") * w / 60,
    ]
    named = {
        "A_第二墙速度下限": V >= RealVal("910/3"),
        "B_第二墙速度上限": V < RealVal("970/3"),
        "C_第一墙位置": X >= RealVal("105.5"),
    }
    return r, k, X, base, named


def enumerate_z3():
    """用 Z3 逐个找解、逐个排除。返回 [(pattern, X)]。"""
    from z3 import Or, Solver, is_true, sat

    r, _, X, base, named = _z3_model()
    s = Solver()
    s.add(base)
    for name, c in named.items():
        s.assert_and_track(c, name)
    found = []
    while s.check() == sat:
        m = s.model()
        pattern = tuple(is_true(m.eval(b, model_completion=True)) for b in r)
        x = m.eval(X, model_completion=True)
        found.append((pattern, Fraction(x.numerator_as_long(), x.denominator_as_long())))
        s.add(Or([b != m.eval(b, model_completion=True) for b in r]))
    return found


def explain_z3(k_wanted):
    """强行要求松 k_wanted 帧。返回 (结果, 冲突条件名的集合)。

    Z3 给的冲突集合不保证最小，这里再自己收一遍：逐个去掉，去掉后仍然无解的就丢。
    """
    from z3 import Solver, unsat

    r, k, _, base, named = _z3_model()

    def is_unsat(names):
        s = Solver()
        s.add(base)
        s.add(k == k_wanted)
        for n in names:
            s.add(named[n])
        return s.check() == unsat

    if not is_unsat(list(named)):
        return "sat", set()
    core = list(named)
    for n in list(core):
        rest = [m for m in core if m != n]
        if is_unsat(rest):
            core = rest
    return "unsat", set(core)


if __name__ == "__main__":
    a, b = enumerate_plain(), enumerate_z3()
    xs = sorted(x for _, x in a)
    print("可行按法数: 直接枚举", len(a), " Z3", len(b))
    print("松右帧数的取值:", sorted({sum(p) for p, _ in a}))
    print("X 范围: %.4f .. %.4f" % (float(xs[0]), float(xs[-1])))
    for want in (1, 3):
        result, core = explain_z3(want)
        total, blocked = blockers_plain(want)
        print(f"松 {want} 帧: {result} 冲突条件: {sorted(core)}  （直接枚举：{total} 种按法，各条件挡掉 {blocked}）")
