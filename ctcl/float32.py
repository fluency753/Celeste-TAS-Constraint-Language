"""单精度浮点的最小工具。

游戏里的速度、位置余量、计时器都是单精度浮点（float32）。要逐位复现，必须照这个规则算
（阶段 0 实测得出，见 results/phase0/reveal.md）：

    一个表达式的中间结果按双精度算，只在"存进单精度变量或当作单精度参数传出去"时
    才舍入到单精度。

所以 `RunAccel * mult * Engine.DeltaTime` 这种三个数连乘，是三个数在双精度下乘完再舍入一次，
不是每乘一步舍入一次。Python 的浮点就是双精度：先照源码的式子直接算，最后包一层 f32()。

最初我按"每一步都舍入"写，空中松开方向时的每帧减速算成 10.833355，模拟器给的是 10.833354，
差在最后一位。改成上面的规则后，人类 1A 整章回放里 900 多帧横向速度逐位相同。
这条规则的可信度是"抽样过"：只在这一次回放覆盖到的表达式上验证过。

每帧时长 DT 是单精度的 0.0166667（引擎的固定步长是 166667 个 100 纳秒），不是 1/60。
阶段 0 实测：速度 240 时每帧位移 4.0000076，重力每帧让纵速变 15.00003。
"""

import struct


def f32(x: float) -> float:
    """舍入到最近的单精度数，再以双精度返回。"""
    return struct.unpack("f", struct.pack("f", x))[0]


DT = f32(0.0166667)
DT_IDEAL = f32(1.0 / 60.0)   # 仅用于对比，游戏不用这个值


def approach(val: float, target: float, max_move: float) -> float:
    """Monocle 的 Calc.Approach：朝 target 移动至多 max_move，不越过。

    max_move 作为单精度参数传入，调用前应已经是单精度值（见 per_frame）。
    """
    if val > target:
        return max(f32(val - max_move), target)
    return min(f32(val + max_move), target)


def per_frame(*factors: float) -> float:
    """若干个单精度因子连乘再乘每帧时长，最后舍入一次。

    例：空中松开方向时的每帧减速 = per_frame(1000.0, f32(0.65)) = 10.833353996...
    """
    product = 1.0
    for x in factors:
        product *= x
    return f32(product * DT)
