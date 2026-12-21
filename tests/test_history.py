"""开发库只比较历史输入。测试用合成键，不需要上游仓库。"""

from ctcl.history import align, describe


def test_visits_are_not_a_name_dictionary():
    assert align(["a", "b", "a"], ["a", "b", "a"]) == [(0, 0), (1, 1), (2, 2)]
    assert align(["a", "b", "a", "c"], ["a", "n", "b", "c"]) == [(1, 2), (3, 3)]
    assert align(["a"], ["b"]) == []


def test_pulses_are_not_excluded_by_jump_count():
    c = describe(["R", "RJ", "R", "RJ", "LZ"], ["R", "R", "RJ", "LZ"])
    assert (c.left, c.suffix, c.old_size, c.new_size) == (1, 3, 1, 0)
    assert c.saved_inputs == 1 and c.jump_delta == -1 and c.same_dashes
    assert c.family == "保留冲向，改跳数" and "跳" in c.controls
    assert describe(("R",), ["R"]) is None


def test_insertion_and_full_rewrite():
    assert describe(["X"], ["X", "X"]).family == "时长"
    c = describe(["R", "RX"], ["LUZ", "R", "K"])
    assert c.family == "冲刺变化"
    assert (c.left, c.suffix, c.saved_inputs) == (0, 0, -1)
    assert "摇杆" in describe([",F,90"], [",F,91"]).controls
    assert describe(["R", "RJ", "RX"], ["R", "RK", "RC"]).family == "保留冲向和跳数"
