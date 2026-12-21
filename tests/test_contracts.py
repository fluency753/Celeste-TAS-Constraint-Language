"""契约本身的检查（不需要模拟器）：几条在阶段 0、1 对模拟器量过的事实，以及实数版与浮点版之间的偏差。

浮点版与模拟器逐位相同这件事，靠 harness.bench 配上模拟器来查，记录在 results/phase1/；
这里只保证代码没有被改坏。偏差的门槛取的是对拍时量到的最大值再放宽一些，它们是抽样量出来的，不是证明的上界。
"""

import random
from fractions import Fraction

import pytest

import contracts
from contracts import air_horizontal, dash_horizontal, jump_vertical
from contracts.common import start_fields
from ctcl.float32 import f32

SITE = {"name": "纸上场地", "air": {"x0": -320, "y0": -120, "w": 380, "h": 150},
        "ground": {"y": 100, "x_min": -300, "x_max": -200}}


def cases_of(contract, n=400, boundary=False, seed=7):
    return contract.generate(random.Random(seed), SITE, n, boundary=boundary)


def exact(pos, counter):
    return Fraction(pos) + Fraction(counter)


def test_air_one_frame_values():
    # 325 的横速按住前进一帧，减 4.3333416；松开一帧，减 10.833354（阶段 0 的预测 P2、P3）
    held = air_horizontal.predict({"set": start_fields(0, 0, 0.0, 0.0, 325.0, 0.0), "inputs": ["R"]})
    free = air_horizontal.predict({"set": start_fields(0, 0, 0.0, 0.0, 325.0, 0.0), "inputs": [""]})
    assert held["rows"][0][2] == f32(325.0 - 4.333341598510742)
    assert free["rows"][0][2] == f32(325.0 - 10.833353996276855)


def test_jump_holds_speed_for_12_frames():
    case = {"set": start_fields(0, 100, 0.0, 0.0, 0.0, 0.0), "inputs": ["J"] * 20, "meta": {"kind": "ground"}}
    vy = [r[3] for r in jump_vertical.predict(case)["rows"]]
    assert vy[:12] == [-105.0] * 12
    assert vy[12] > -105.0


def test_dash_timeline():
    case = {"set": start_fields(0, 0, 0.0, 0.0, 100.0, 50.0, Facing="Right"), "inputs": ["R,X"] * 15,
            "meta": {"dir": 1, "held": 1}}
    rows = dash_horizontal.predict(case)["rows"]
    assert [r[2] for r in rows[:4]] == [0.0] * 4 and len({r[0] for r in rows[:4]}) == 1     # 按下 + 冻结 3 帧
    assert [r[2] for r in rows[4:14]] == [240.0] * 10                                        # 10 帧冲刺速度
    assert rows[14][2] == 160.0 and rows[14][4] == "Normal"                                  # 结束
    assert all(r[4] == "Dash" for r in rows[:14])


def test_dash_keeps_faster_speed_only_when_same_direction():
    def first_speed(vx0, d):
        case = {"set": start_fields(0, 0, 0.0, 0.0, vx0, 0.0, Facing="Right" if d > 0 else "Left"),
                "inputs": ["R,X" if d > 0 else "L,X"] * 15, "meta": {"dir": d, "held": d}}
        return dash_horizontal.predict(case)["rows"][4][2]
    assert first_speed(300.0, 1) == 300.0
    assert first_speed(240.0, 1) == 240.0
    assert first_speed(-300.0, 1) == 240.0
    assert first_speed(-300.0, -1) == -300.0


@pytest.mark.parametrize("contract", list(contracts.ALL.values()), ids=list(contracts.ALL))
def test_every_mutant_differs_somewhere(contract):
    # 边界用例要多一些："逢半进一"那个写错的版本只在余量恰好落在进位点时才露馅（对拍时 1 万个边界用例里 141 个）
    cases = cases_of(contract) + cases_of(contract, 3000, boundary=True)
    for name, wrong in contract.MUTANTS.items():
        assert any(wrong(c) != contract.predict(c) for c in cases), name


def test_air_real_version_stays_close():
    worst = {("v", False): 0.0, ("v", True): 0.0, ("x", False): 0.0, ("x", True): 0.0}
    for case in cases_of(air_horizontal, 1500):
        if not air_horizontal.in_fast_form(case):
            continue
        pred = air_horizontal.predict(case)
        start = case["set"]
        dx = abs(exact(pred["end"]["pos"][0], pred["end"]["counter"][0]) - exact(start["Position"][0], start["movementCounter"][0]))
        v_end = abs(Fraction(pred["rows"][-1][2]))
        for ideal in (False, True):
            v, x = air_horizontal.real(case, ideal)
            worst[("v", ideal)] = max(worst[("v", ideal)], float(abs(v - v_end)))
            worst[("x", ideal)] = max(worst[("x", ideal)], float(abs(x - dx)))
    assert worst[("v", False)] < 2e-4 and worst[("x", False)] < 6e-5      # 对拍量到 1.09e-4、3.5e-5
    assert worst[("v", True)] < 6e-4 and worst[("x", True)] < 4e-4        # 对拍量到 4.55e-4、2.9e-4


def test_jump_real_version_stays_close():
    worst = 0.0
    for case in cases_of(jump_vertical, 1500):
        if case["meta"]["kind"] != "ground":
            continue
        pred, start = jump_vertical.predict(case), case["set"]
        rise = exact(start["Position"][1], start["movementCounter"][1]) - exact(pred["end"]["pos"][1], pred["end"]["counter"][1])
        worst = max(worst, float(abs(jump_vertical.real_rise(case) - rise)))
    assert worst < 1.5e-4                                                  # 对拍量到 8.9e-5


def test_dash_real_version_stays_close():
    worst = {False: 0.0, True: 0.0}
    for case in cases_of(dash_horizontal, 1500):
        pred, start = dash_horizontal.predict(case), case["set"]
        dx = abs(exact(pred["end"]["pos"][0], pred["end"]["counter"][0]) - exact(start["Position"][0], start["movementCounter"][0]))
        for ideal in (False, True):
            worst[ideal] = max(worst[ideal], float(abs(dash_horizontal.real_distance(case, ideal) - dx)))
    assert worst[False] < 5e-6 and worst[True] < 2e-4                      # 对拍量到 2.7e-6、1.4e-4
