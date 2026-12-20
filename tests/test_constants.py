"""常数表的自动测试。

Player.cs 不在仓库里。设了环境变量 PLAYER_CS 指向该文件时做完整核对，否则跳过那一项。
"""

import os
import sys
from fractions import Fraction
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from ctcl import constants as K  # noqa: E402
from ctcl.float32 import DT, f32  # noqa: E402


def test_names_unique_and_lines_increasing():
    names = [c.name for c in K.CONSTS]
    assert len(names) == len(set(names))
    lines = [c.line for c in K.CONSTS]
    assert lines == sorted(lines)


def test_per_frame_values_used_in_docs():
    # 文档和推导里反复用到的每帧折算（理想的 1/60 下）
    air = K.value("AirMult")
    assert K.per_frame("Gravity") == 15
    assert K.per_frame("Gravity") / 2 == Fraction(15, 2)
    assert K.per_frame("RunReduce") * air == Fraction(13, 3)        # 空中超速按住前进
    assert K.per_frame("RunAccel") * air == Fraction(65, 6)         # 空中松开方向
    assert K.per_frame("RunAccel") * air - K.per_frame("RunReduce") * air == Fraction(13, 2)
    assert K.per_frame("DuckFriction") == Fraction(25, 3)
    assert K.per_frame("DashSpeed") == 4
    assert K.value("EndDashSpeed") * K.value("EndDashUpMult") / 60 == 2
    assert K.value("SuperJumpH") * K.value("DuckSuperJumpXMult") == 325
    assert K.value("JumpSpeed") * K.value("DuckSuperJumpYMult") == Fraction(-105, 2)
    assert K.value("SuperWallJumpH") == 170 and K.value("WallJumpHSpeed") == 130
    assert K.DASH_FREEZE * 60 == 3


def test_float32_helper():
    assert f32(0.1) != 0.1                    # 0.1 在单精度里不精确
    assert f32(0.5) == 0.5
    assert abs(DT - 0.0166667) < 1e-9


def test_against_player_cs():
    path = os.environ.get("PLAYER_CS")
    if not path:
        pytest.skip("没有设置 PLAYER_CS")
    from check_constants import check
    assert check(Path(path)) == []


def test_per_frame_float_values_measured_in_phase0():
    # 阶段 0 实测：下面这些每帧增量与模拟器逐位相同（见 results/phase0/reveal.md）
    from ctcl.float32 import per_frame
    air = f32(0.65)
    assert per_frame(400.0, air) == 4.333341598510742       # 空中超速按住前进
    assert per_frame(1000.0, air) == 10.833353996276855     # 空中不按或按反向
    assert per_frame(400.0) == 6.666679859161377            # 地面超速按住前进
    assert per_frame(1000.0) == 16.666698455810547          # 地面不按或按反向
    assert per_frame(500.0) == 8.333349227905273            # 蹲地摩擦
    assert per_frame(900.0) == 15.000029563903809           # 重力
    assert per_frame(900.0, 0.5) == 7.500014781951904       # 半重力
    assert f32(240.0 * DT) == 4.000007629394531             # 冲刺每帧位移
    # 每一步都舍入的算法会在最后一位出错，留作反例
    assert f32(f32(1000.0 * air) * DT) != per_frame(1000.0, air)
