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
