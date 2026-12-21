"""玩家物理常数。

每个数都带出处：开发者 2018 年公开的 Player.cs（NoelFB/Celeste，MIT 许可）。
这里只记"名字、字面值、行号"，不拷贝源码。公开版是 2018 年的，和现行游戏
可能有出入；能不能用于契约，以 docs/constants.md 里"模拟器验过"一栏为准。

数值用 Fraction 按源码字面保存（0.65 就是 65/100）。游戏实际用单精度浮点，
浮点下的取值见 ctcl/float32.py。
"""

from dataclasses import dataclass
from fractions import Fraction

SOURCE = {
    "repo": "https://github.com/NoelFB/Celeste",
    "commit": "1b0ce45c75e05649ae91b44a8bb6b196684e4352",
    "path": "Source/Player/Player.cs",
    "sha256": "7a8606d886c083b1f16932c919564a612e17d5c8418aec01421f877e9e92be5b",
    "lines": 5471,
    "license": "MIT",
}


@dataclass(frozen=True)
class Const:
    name: str          # Player.cs 里的名字
    text: str          # 等号右边的原文，用来对源码核对
    value: Fraction    # 按字面算出的值
    line: int          # 行号（从 1 开始）
    unit: str
    meaning: str


def _c(name, text, value, line, unit, meaning):
    return Const(name, text, Fraction(value), line, unit, meaning)


CONSTS = [
    _c("MaxFall", "160f", "160", 23, "px/s", "最大下落速度"),
    _c("Gravity", "900f", "900", 24, "px/s^2", "重力"),
    _c("HalfGravThreshold", "40f", "40", 25, "px/s", "按住跳且纵速绝对值小于它时重力减半"),
    _c("FastMaxFall", "240f", "240", 27, "px/s", "按下时的最大下落速度"),
    _c("FastMaxAccel", "300f", "300", 28, "px/s^2", "最大下落速度向 240 靠拢的快慢"),
    _c("MaxRun", "90f", "90", 30, "px/s", "跑步速度上限"),
    _c("RunAccel", "1000f", "1000", 31, "px/s^2", "横向加速（不超速，或没按前进时）"),
    _c("RunReduce", "400f", "400", 32, "px/s^2", "超速且按住前进时的回落"),
    _c("AirMult", ".65f", "65/100", 33, "倍数", "空中横向加减速的系数"),
    _c("DuckFriction", "500f", "500", 40, "px/s^2", "蹲在地上时的摩擦"),
    _c("DodgeSlideSpeedMult", "1.2f", "12/10", 44, "倍数", "贴地斜下冲的横速倍数"),
    _c("DuckSuperJumpXMult", "1.25f", "125/100", 45, "倍数", "Hyper 的横速倍数"),
    _c("DuckSuperJumpYMult", ".5f", "1/2", 46, "倍数", "Hyper 的纵速倍数"),
    _c("JumpGraceTime", "0.1f", "1/10", 48, "s", "土狼时间"),
    _c("JumpSpeed", "-105f", "-105", 49, "px/s", "起跳纵速"),
    _c("JumpHBoost", "40f", "40", 50, "px/s", "起跳时按着方向得到的横向加速"),
    _c("VarJumpTime", ".2f", "2/10", 51, "s", "可变跳：按住跳能维持起跳纵速的时间"),
    _c("WallSpeedRetentionTime", ".06f", "6/100", 54, "s", "撞墙后横速的保留时间"),
    _c("WallJumpHSpeed", "MaxRun + JumpHBoost", "130", 58, "px/s", "墙跳横速"),
    _c("SuperJumpSpeed", "JumpSpeed", "-105", 68, "px/s", "Super 的纵速"),
    _c("SuperJumpH", "260f", "260", 69, "px/s", "Super 的横速"),
    _c("SuperWallJumpSpeed", "-160f", "-160", 70, "px/s", "蹭墙跳（wallbounce）纵速"),
    _c("SuperWallJumpVarTime", ".25f", "25/100", 71, "s", "蹭墙跳的可变跳时间"),
    _c("SuperWallJumpH", "MaxRun + JumpHBoost * 2", "170", 73, "px/s", "蹭墙跳横速"),
    _c("DashSpeed", "240f", "240", 75, "px/s", "冲刺速度"),
    _c("EndDashSpeed", "160f", "160", 76, "px/s", "冲刺结束时的速度"),
    _c("EndDashUpMult", ".75f", "75/100", 77, "倍数", "冲刺结束时向上的纵速再乘它"),
    _c("DashTime", ".15f", "15/100", 78, "s", "冲刺持续时间"),
    _c("DashCooldown", ".2f", "2/10", 79, "s", "冲刺冷却"),
    _c("DashRefillCooldown", ".1f", "1/10", 80, "s", "冲刺后多久才能在地面恢复冲刺"),
    _c("DashAttackTime", ".3f", "3/10", 84, "s", "冲刺判定（可蹭墙跳等）的持续时间"),
    _c("ReboundSpeedX", "120f", "120", 92, "px/s", "冲刺撞上会反弹的块时的横速"),
    _c("ReboundSpeedY", "-120f", "-120", 93, "px/s", "同上，纵速"),
    _c("ReboundVarJumpTime", ".15f", "15/100", 94, "s", "同上，之后的可变跳时间"),
    _c("LiftYCap", "-130f", "-130", 124, "px/s", "从运动的块上得到的向上速度的上限"),
    _c("LiftXCap", "250f", "250", 125, "px/s", "从运动的块上得到的横向速度的上限"),
    _c("SpacePhysicsMult", ".6f", "6/10", 2782, "倍数", "太空房间里最大横速和重力的系数"),
]

BY_NAME = {c.name: c for c in CONSTS}

# 冲刺冻结 0.05 秒不是具名常数，写在 DashBegin 里（第 3449 行：Celeste.Freeze(.05f)）。
DASH_FREEZE = Fraction(5, 100)
DASH_FREEZE_LINE = 3449


def value(name: str) -> Fraction:
    return BY_NAME[name].value


def per_frame(name: str, fps: int = 60) -> Fraction:
    """把"每秒"折算成"每帧"。fps=60 是理想值；真实的每帧时长见 docs/conventions.md。"""
    return BY_NAME[name].value / fps
