from fractions import Fraction as F
from itertools import product

import pytest

from ctcl.flight_check import divergence
from ctcl.landing import Fall, Landing
from ctcl.moments import Flight
from ctcl.physics import air_step_y, move_axis


def forward(q, held, releases, dx, dy, floor):
    """不用松键矩或反向区间，逐步检查同一理想接触模型。"""
    x, v = q.flight.x+dx, q.flight.vx
    f = q.fall
    y, c, vy, timer = f.y+dy, f.counter, f.vy, f.timer
    for h, r in zip(held, releases):
        x0, y0, vy0 = x, y, vy
        v -= F(65, 6) if r else F(13, 3)
        x += v / 60
        vy, timer = air_step_y(vy, h, f.auto, timer, f.jump_speed)
        y, c = move_axis(y, c, vy)
    lo, hi = q.left-F(7, 2), q.right+F(7, 2)
    return (v >= floor and lo <= x < hi and vy >= 0 and y0 <= q.top <= y
            and not (vy0 >= 0 and y0 == q.top and x0 >= lo))


@pytest.mark.parametrize("x,vy,top,floor", [
    (F(0), -30, 2, 0), (F(-3), 0, 4, 175), (F(1, 4), 15, 3, 150),
    (F(2), -15, 1, 0), (F(1), -105, 0, 0), (F(1), 10, 3, 210),
])
def test_count_reconstruction_and_minimum_shift(x, vy, top, floor):
    q = Landing(Flight(x, 200, 3, (0, 1, 2)), Fall(0, 0, vy), 14, 22, top)
    bits = list(product((0, 1), repeat=3))
    result = q.solve(bits, floor)
    expected = {(h, r) for h in bits for r in bits if forward(q, h, r, 0, 0, floor)}
    assert result.count == len(expected)
    assert set(result.patterns()) == expected
    # 入口平移不改变末速和末帧上升方向。
    if floor == 210 or vy == -105:
        assert result.shift is None
    else:
        dx, dy = result.shift
        assert any(forward(q, h, r, dx, dy, floor) for h in bits for r in bits)
        norm = abs(dx)+abs(dy)
        assert not any(forward(q, h, r, i, j, floor)
                       for i, j in product(range(-norm, norm+1), repeat=2) if abs(i)+abs(j) < norm
                       for h in bits for r in bits)


def test_side_entry_and_open_edges():
    # 静止竖速、整数 Y 不变，已在台上的上一步不应计为新落台。
    def count(x):
        q = Landing(Flight(x, 180, 1, (0,)), Fall(0, 0, 0), 10, 20, 0)
        return q.solve([(0,)]).count
    assert count(F(13, 2)) == 0
    assert count(F(13, 2)-F(1, 100)) == 2
    q = Landing(Flight(F(3), F(643, 3), 1, (0,)), Fall(0, 0, 0), 10, 20, 0)
    # 全按位移 3.5，恰好在理想半开区间的左界。
    assert q.solve([(0,)]).count == 1
    assert Landing(q.flight, q.fall, -5, 3, 0).solve([(0,)]).count == 0


def test_parent_guard_before_terminal_contact():
    q = Landing(Flight(0, 200, 2, (0, 1)), Fall(-1, 0, 0, -0.000001), 8, 16, 0)
    trace = [(3.2611, -.75, 195.6667, 15), (6.45, 0, 191.3333, 0)]
    assert divergence(q, (0, 0), (0, 0), trace) is None
    assert divergence(q, (1, 0), (0, 0), trace) == (1, "y")
    assert divergence(q, (0, 0), (0, 1), trace) == (2, "x")
    with pytest.raises(ValueError):
        divergence(q, (0,), (0,), trace)


def test_reject_unsupported_inputs():
    flight = Flight(0, 200, 2, (0,))
    with pytest.raises(ValueError):
        Landing(flight, Fall(0, 0, 0), 0, 8, 0)
    q = Landing(Flight(0, 200, 2, (0, 1)), Fall(0, 0, 0), 0, 8, 0)
    for hs in ([], [(0,)], [(0, 1), (0, 1)], [(1, 2)]):
        with pytest.raises(ValueError):
            q.solve(hs)
    with pytest.raises(ValueError):
        Fall(0, .6, -10)


def test_city_two_landing_relaxation():
    # 只用原稿测得的局部边界参数。平移后的数字属于数学反事实，不是模拟见证。
    def solve(n, dx=0, dy=0):
        x = F(949398347, 2097152) + dx
        flight = Flight(x, F(10474829, 32768), n, tuple(range(n)))
        fall = Fall(-77+dy, -.45591944456100464, 30.00027084350586)
        holds = {tuple(int(a <= i < b) for i in range(n))
                 for a in range(n+1) for b in range(a, n+1)}
        return Landing(flight, fall, 496, 544, -64).solve(sorted(holds))

    assert solve(8).count == 87
    assert solve(7).count == 0 and solve(7).shift == (5, 3)
    assert solve(7, 5, 0).count == solve(7, 0, 3).count == 0
    assert solve(7, 5, 3).count == 154


def test_envelopes_only_move_the_lines_by_the_measured_slack():
    """对模拟器核对到的方向：真实位置总在理想投影前方，至多约路程的百万分之二。"""
    flight = Flight(F(100), F(240), 6, tuple(range(6)))
    fall = Fall(0, 0.0, 60.0)
    ideal = Landing(flight, fall, 120, 160, 40)
    outer = Landing(flight, fall, 120, 160, 40, envelope="outer")
    inner = Landing(flight, fall, 120, 160, 40, envelope="inner")
    slack = ideal.slack
    assert 0 < slack < F(1, 1000)
    c0, l0 = ideal._horizontal
    c1, l1 = outer._horizontal
    c2, l2 = inner._horizontal
    assert (c1.low, c1.high, l1.high) == (c0.low-slack, c0.high, l0.high)
    assert (c2.low, c2.high, l2.high) == (c0.low, c0.high-slack, l0.high-slack)
    with pytest.raises(ValueError):
        Landing(flight, fall, 120, 160, 40, envelope="宽")


def test_outer_keeps_and_inner_drops_a_line_grazing_entry():
    """入口调到"全程按住时理想位置只差十万分之一像素到近沿"：原式不收，宁宽版收。"""
    n = 5
    probe = Flight(F(0), F(200), n, tuple(range(n)))
    reach = probe.position.at(0, 0)
    start = F(120) - 3 - F(1, 2) - F(1, 10**5) - reach
    flight = Flight(start, F(200), n, tuple(range(n)))
    fall = Fall(0, 0.0, 100.0)
    holds = [(0,)*n]
    y = 0
    counter, vy = 0.0, 100.0
    for _ in range(n):
        vy, _ = air_step_y(vy, False, False, 0.0, 0.0)
        y, counter = move_axis(y, counter, vy)
    args = (flight, fall, 120, 160, y)
    pressed = ((0,)*n, (0,)*n)
    assert pressed not in set(Landing(*args).solve(holds).patterns())
    assert pressed in set(Landing(*args, envelope="outer").solve(holds).patterns())
    assert pressed not in set(Landing(*args, envelope="inner").solve(holds).patterns())


def test_drift_shifts_every_step_before_the_move():
    """恒定逆风 400：每步先向后挪 2/3 像素。末步多挪 n 次，上一步多挪 n-1 次。"""
    n = 4
    flight = Flight(F(100), F(240), n, tuple(range(n)))
    fall = Fall(0, 0.0, 60.0)
    calm = Landing(flight, fall, 120, 160, 40)
    wind = Landing(flight, fall, 120, 160, 40, drift=F(-2, 3))
    assert wind._horizontal[0].expr.base == calm._horizontal[0].expr.base - F(2, 3)*n
    assert wind._horizontal[1].expr.base == calm._horizontal[1].expr.base - F(2, 3)*(n-1)
    with pytest.raises(ValueError):
        Landing(flight, fall, 120, 160, 40, drift=-0.6667)
