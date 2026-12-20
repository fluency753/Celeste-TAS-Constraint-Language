"""已知答案对照：1A 第二房的小模型必须复现 15 种、只能松 2 帧、位置范围和两个冲突条件。"""

import importlib.util
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("model", ROOT / "cases" / "1a_room2_release" / "model.py")
model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model)


def test_plain_enumeration():
    found = model.enumerate_plain()
    assert len(found) == 15
    assert {sum(p) for p, _ in found} == {2}
    xs = sorted(x for _, x in found)
    assert round(float(xs[0]), 4) == 105.6667
    assert round(float(xs[-1]), 4) == 106.5334
    assert xs[0] == Fraction("108.5917") - Fraction(13, 2) * 27 / 60
    assert xs[-1] == Fraction("108.5917") - Fraction(13, 2) * 19 / 60


def test_z3_agrees_with_plain():
    assert sorted(model.enumerate_z3()) == sorted(model.enumerate_plain())


def test_explain_one_frame():
    result, core = model.explain_z3(1)
    assert result == "unsat" and core == {"B_第二墙速度上限"}
    total, blocked = model.blockers_plain(1)
    assert total == 6 and blocked["B_第二墙速度上限"] == 6      # 6 种全被 B 挡掉
    assert blocked["A_第二墙速度下限"] == 0


def test_explain_three_frames():
    result, core = model.explain_z3(3)
    assert result == "unsat" and core == {"C_第一墙位置"}
    total, blocked = model.blockers_plain(3)
    assert total == 20 and blocked["C_第一墙位置"] == 20        # 20 种全被 C 挡掉
    assert blocked["A_第二墙速度下限"] == 0 and blocked["B_第二墙速度上限"] == 0


def test_explain_two_frames_is_sat():
    assert model.explain_z3(2) == ("sat", set())
