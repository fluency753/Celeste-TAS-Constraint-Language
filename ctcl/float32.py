"""单精度浮点的最小工具。

游戏用单精度浮点（float32）。Python 的浮点是双精度，两个 float32 的和、积在
双精度里是精确的，所以"先用双精度算、再舍入到 float32"等于一次真正的 float32
运算。每一步运算都要包一层 f32()，顺序要和源码的运算顺序一致。

DT 的取值（0.0166667，而不是 1/60）是凭社区资料记下的，阶段 0 用模拟器检验，
结论见 results/phase0/。
"""

import struct


def f32(x: float) -> float:
    """舍入到最近的 float32，再以双精度返回。"""
    return struct.unpack("f", struct.pack("f", x))[0]


# 每帧时长。待模拟器检验：FNA 的固定步长是 166667 个 100 纳秒，换成秒是 0.0166667。
DT = f32(0.0166667)
DT_IDEAL = f32(1.0 / 60.0)


def approach(val: float, target: float, max_move: float) -> float:
    """Monocle 的 Calc.Approach：朝 target 移动至多 max_move，不越过。"""
    if val > target:
        return max(f32(val - max_move), target)
    return min(f32(val + max_move), target)
