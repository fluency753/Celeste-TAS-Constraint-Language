import pytest

from ctcl.zip_phase import Activation, Rider, Zip, forecast


HORIZONTAL = Zip(3312, -2016, 24, 40, 3448, -2016)
VERTICAL = Zip(3240, -1752, 48, 16, 3240, -1808)


def test_sides_and_corners():
    # 右侧与块仅边缘相接，不能把水平按键当作已发生的侧探。
    assert not HORIZONTAL.touches(Rider(3340, -1973, 11))
    assert HORIZONTAL.touches(Rider(3340, -1973, 11, -1))
    assert not HORIZONTAL.touches(Rider(3340, -1973, 11, 1))
    assert not HORIZONTAL.touches(Rider(3340, -1965, 11, -1))
    assert HORIZONTAL.touches(Rider(3308, -2000, 6, 1))
    assert not VERTICAL.touches(Rider(3236, -1752, 11))
    assert VERTICAL.touches(Rider(3237, -1752, 6))
    assert not VERTICAL.touches(Rider(3237, -1752, 6, 1))


def test_first_ride_and_incomplete_data():
    free = Rider(3236, -1752, 11)
    hit = Rider(3237, -1752, 11)
    assert forecast(VERTICAL, [free]*39) is None
    assert forecast(VERTICAL, [free]*39+[hit, hit]) == Activation(40, 48, 50, 77)
    with pytest.raises(ValueError):
        forecast(VERTICAL, [free, None, hit])
    with pytest.raises(ValueError):
        Rider(3236.5, -1752, 11)
    with pytest.raises(ValueError):
        Zip(0, 0, 8, 8, 0, 0)


def test_progress_is_not_integer_motion():
    for block, delay in ((VERTICAL, 10), (HORIZONTAL, 9), (Zip(0, 0, 8, 8, -35, 17), 11)):
        assert block.position(8) == block.start
        assert block.delay() == delay
        assert block.position(delay) != block.start
        assert block.position(37) == block.target
    with pytest.raises(ValueError):
        HORIZONTAL.position(38)
    with pytest.raises(ValueError):
        HORIZONTAL.delay(0)


def test_reverse_queries():
    assert HORIZONTAL.trigger_by(61, 45) == 38
    assert HORIZONTAL.position(22)[0] == 3352
    assert HORIZONTAL.position(23)[0] == 3357
    assert HORIZONTAL.trigger_by(61, 137) is None
    for x in range(1, 137):
        earliest = HORIZONTAL.delay(x)
        assert HORIZONTAL.position(earliest-1)[0] < HORIZONTAL.x+x <= HORIZONTAL.position(earliest)[0]
