"""相邻跳键之间转移时长，旧稿的第二跳不移位。"""

import pytest

from ctcl.relay import Relay, relays
from ctcl.retime import skeleton


FRAMES = ("R", "RJ", "LX", "DC", "R", "R", "R", "RK", "", "", "RDX")


def test_transfer_across_dashes():
    proposals = list(relays(FRAMES))
    assert [p.transfer for p in proposals] == [0, 1, 2, 3]
    for p in proposals:
        changed = p.apply(FRAMES)
        assert len(changed) == len(FRAMES)-1
        assert changed[1+p.transfer] == "RJ" and changed[7] == "RK" and changed[9] == "RDX"
        assert skeleton(changed) == skeleton(FRAMES)
    assert len(list(relays(FRAMES, max_transfer=1))) == 2
    assert list(relays(FRAMES, max_gap=8)) == []
    assert list(relays(FRAMES, max_gap=9)) == proposals


def test_controls_and_invalid_requests():
    edits = list(relays(FRAMES, save=0))
    assert edits[0].apply(FRAMES) == FRAMES
    assert all(len(e.apply(FRAMES)) == len(FRAMES) for e in edits)
    assert list(relays(FRAMES[:2] + ("S",) + FRAMES[3:])) == []
    assert list(relays(FRAMES, save=3)) == []
    assert list(relays(("R", "J", "K", "X"))) == []
    with pytest.raises(ValueError):
        list(relays(FRAMES, max_transfer=-1))
    with pytest.raises(ValueError):
        Relay(1, 7, 10, 4, 1).apply(FRAMES)
