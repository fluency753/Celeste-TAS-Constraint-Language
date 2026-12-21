"""仅用合成输入和假回放器测试测量协议。"""

from itertools import product

import pytest

from ctcl.retime import Edit, Retime, skeleton
from ctcl.windows import Exit, Finish, Result, Trial, card, measure, relaxations


KEYS = ("J", "J", "S", "DO", "", "R", "R", "R", "R", "RUX", "RUX", "K")
PLAN = Retime()
BASE = Finish(Exit("b", len(KEYS), 20), 80)


def test_coverage_and_inverse():
    found = list(PLAN.proposals(KEYS))
    # 单个准备段；暴力扫三个独立变量，对照消元后的集合。
    expected = set()
    for d, a, b in product(range(5), repeat=3):
        if a-d-b == 1:
            expected.add(("J",)*(2+d) + ("S", "DO", "") + ("R",)*(4-a) + ("RUX",)*(2+b) + ("K",))
    outputs = [e.apply(KEYS) for e in found]
    assert set(outputs) == expected and len(outputs) == len(expected)
    assert all(skeleton(p) == skeleton(KEYS) for p in outputs)
    assert all(e.saved_inputs == 1 and e.dash == 9 for e in found)
    assert {e.family for e in found} == {"单删", "两处", "联动"}
    assert all(e.before is None for e in Retime(lookback=6).proposals(KEYS))
    assert any(e.before == 1 for e in Retime(lookback=7).proposals(KEYS))


def test_guard_and_command_edges():
    assert list(PLAN.proposals(("R", "J", "X"))) == []  # 不能吞掉一次跳
    assert list(PLAN.proposals(("X", "", "X"))) == []  # 不能合并两次冲
    assert list(PLAN.proposals(("J", "S", "X"))) == []
    assert list(PLAN.proposals(("X", "X", "J"))) == []
    assert all(e.before != 0 for e in PLAN.proposals(("J", "Z", "R", "R", "X")))
    assert list(PLAN.proposals(())) == []
    for bad in ["F,0", "RL", "JJ", "DU", "1", " "]:
        with pytest.raises(ValueError):
            list(PLAN.proposals(("R", bad, "X")))
    for args in [(0, 2), (2, 1), (1, 4, -1), (True, 4)]:
        with pytest.raises(ValueError):
            Retime(*args)
    with pytest.raises(ValueError):
        Edit(None, 9, 5, 0, 0).apply(KEYS)


def test_cross_is_an_old_input_constraint_not_an_event_claim():
    expected = [e for e in PLAN.proposals(KEYS) if e.delay]
    assert list(Retime(cross=(2,)).proposals(KEYS)) == expected
    assert list(Retime(cross=(1, 9)).proposals(KEYS)) == []
    assert list(Retime(cross=()).proposals(KEYS)) == []
    with pytest.raises(ValueError):
        list(Retime(cross=(len(KEYS),)).proposals(KEYS))


class Fake:
    def __init__(self):
        self.calls = []

    def local(self, variants):
        if variants == [KEYS]:
            return [Trial(BASE.exit)]
        def trial(p):
            if p.count("J") == 3:
                return Trial(Exit("b", len(p), 19))
            return Trial(None)
        return [trial(p) for p in variants]

    def chapter(self, variant):
        self.calls.append(variant)
        return Finish(Exit("b", len(variant), 19), 79 if variant.count("RUX") < 4 else None)


def test_only_local_hits_replayed_and_static_card():
    replay = Fake()
    results = measure(KEYS, PLAN, replay, BASE)
    assert len(replay.calls) == 3
    assert len([r for r in results if r.status == "未兑现"]) == 1
    assert len([r for r in results if r.status == "章末提前"]) == 2
    assert relaxations(results) == {frozenset({"准备段不加长"}): [Edit(1, 9, 2, 1, 0)]}
    assert relaxations(results, {})[frozenset()] == [Edit(1, 9, 2, 1, 0), Edit(1, 9, 3, 1, 1)]
    assert not relaxations([])
    text = card("A", "rev", PLAN, BASE, results)
    assert "| 10 | 2 | 1 / 2 / 0 | 19 | 79 | 章末提前 |" in text
    assert "未兑现 1" in text and "极小解锁集：准备段不加长" in text


def test_gate_not_input_count_and_no_silent_loss():
    class Fault(Fake):
        def local(self, variants):
            if variants == [KEYS]:
                return [Trial(BASE.exit)]
            return [Trial(Exit("other", 11, 19)), Trial(Exit("b", 11, 20)),
                    Trial(Exit("b", 10, 19)), Trial(None, "timeout")] + [Trial(None)] * (len(variants)-4)
    replay = Fault()
    results = measure(KEYS, PLAN, replay, BASE)
    assert not replay.calls and sum(r.status == "未知" for r in results) == 1
    replay.local = lambda _: [Trial(BASE.exit)]
    with pytest.raises(ValueError, match="返回数"):
        measure(KEYS, PLAN, replay, BASE)
    replay.local = lambda _: [Trial(None)]
    with pytest.raises(ValueError, match="对照"):
        measure(KEYS, PLAN, replay, BASE)


def test_inconsistent_replay_and_unknown_cannot_be_witnesses():
    edit = Edit(None, 9, 1, 0, 0)
    hit = Exit("b", 11, 19)
    for end in [Finish(Exit("c", 11, 19), 79), Finish(hit, 79, "warning"), Finish(None, None)]:
        row = Result(edit, Trial(hit), end, 80)
        assert row.status == "未知" and not relaxations([row])
    assert Result(edit, Trial(hit), Finish(hit, 19), 19).status == "未兑现"
    with pytest.raises(ValueError):
        Finish(hit, 18)
