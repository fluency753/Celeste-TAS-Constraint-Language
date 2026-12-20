"""阶段 0 密封预测用到的数字，全部由这里算出，可重跑。

只用到：Player.cs 里核对过的常数（ctcl/constants.py）、单精度运算（ctcl/float32.py），
以及我对引擎行为的记忆（每帧时长、计时器逐帧递减的写法）。运行时没有接触过模拟器。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ctcl.float32 import DT, approach, f32  # noqa: E402

AIR = f32(0.65)
G = f32(900 * DT)
G_HALF = f32(f32(900 * 0.5) * DT)


def jump_hold(frames=30):
    """地面起跳并一直按住跳。返回从起跳帧开始的逐帧纵速。"""
    vy, timer, out = -105.0, f32(0.2), [-105.0]
    for _ in range(frames - 1):
        if timer > 0:
            timer = f32(timer - DT)
        g = G_HALF if abs(vy) < 40 else G
        vy = approach(vy, 160.0, g)
        if timer > 0:
            vy = min(vy, -105.0)
        out.append(vy)
    return out


def jump_tap(frames=14):
    """只按一帧跳。"""
    vy, out = -105.0, [-105.0]
    for _ in range(frames - 1):
        vy = approach(vy, 160.0, G)
        out.append(vy)
    return out


def frames_still_positive(start):
    """计时器从 start 起每帧减 DT，返回"减完后仍大于 0"的次数。

    可变跳是这种写法：先减，再看是否大于 0。
    """
    t, n = f32(start), 0
    while True:
        t = f32(t - DT)
        if t <= 0:
            return n
        n += 1


def frames_waiting(start):
    """返回"减之前大于 0"的帧数。

    协程等待和撞墙保速是这种写法：这一帧先看是否大于 0，大于就只减不做别的。
    """
    return frames_still_positive(start) + 1


if __name__ == "__main__":
    fmt = lambda xs: ", ".join(f"{x:.5f}" for x in xs)
    print("DT =", repr(DT))
    print("空中超速按住前进 每帧", f"{f32(f32(400 * AIR) * DT):.6f}")
    print("空中不按或按反向   每帧", f"{f32(f32(1000 * AIR) * DT):.6f}")
    print("地面超速按住前进 每帧", f"{f32(400 * DT):.6f}")
    print("地面不按或按反向   每帧", f"{f32(1000 * DT):.6f}")
    print("蹲地摩擦           每帧", f"{f32(500 * DT):.6f}")
    print("重力 每帧", f"{G:.6f}", " 半重力 每帧", f"{G_HALF:.6f}")
    print("按住跳:", fmt(jump_hold(30)))
    print("点一下跳:", fmt(jump_tap(14)))
    print("位移 每帧: 240 →", f"{f32(240 * DT):.7f}", " 160 →", f"{f32(160 * DT):.7f}",
          " 325 →", f"{f32(325 * DT):.7f}")
    d = f32(2 ** 0.5 / 2)
    print("斜冲每轴", f"{f32(240 * d):.5f}", " 结束横", f"{f32(160 * d):.5f}",
          " 结束纵", f"{-f32(f32(160 * d) * f32(0.75)):.5f}")
    print("可变跳 0.2 秒: 起跳帧之后还能压住纵速", frames_still_positive(0.2), "帧")
    print("冲刺 0.15 秒: 设速那一帧之后还有", frames_waiting(0.15), "帧保持冲刺速度")
    print("冻结 0.05 秒: 冻结", frames_waiting(0.05), "帧")
    print("保速 0.06 秒: 撞墙那一帧之后还有", frames_waiting(0.06), "次检查机会")
