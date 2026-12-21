import pytest

from ctcl.bounce_block import Block, Bounce
from ctcl.float32 import f32

# 核心章 B 面的一块 48×24 的弹跳块。下面写死的数都是对模拟器逐帧读到的值。
BLOCK = Block(10224, -4264, 48, 24)


def test_touch_needs_feet_on_top_one_pixel_overlap_and_not_rising():
    assert not BLOCK.touched_from_top(10220, -4264, 0.0)      # 身体右沿正好贴着块左沿，没搭上
    assert BLOCK.touched_from_top(10221, -4264, 0.0)          # 搭上 1 像素
    assert BLOCK.touched_from_top(10275, -4264, 160.0)        # 以最大下落速度擦过右上角
    assert not BLOCK.touched_from_top(10276, -4264, 0.0)
    assert not BLOCK.touched_from_top(10248, -4265, 0.0)      # 脚底比块顶高 1 像素
    assert not BLOCK.touched_from_top(10248, -4264, -30.0)    # 正在上升，不算


def test_direction_points_from_block_center_to_player_center():
    dx, dy = BLOCK.direction(10275, -4264)
    assert (dx, dy) == (f32(0.839153), f32(-0.5438955))
    assert BLOCK.direction(10248, -4264) == (0.0, -1.0)
    # 蹲着时碰撞箱矮，中心低，方向更平
    assert BLOCK.direction(10275, -4264, 6)[0] > dx
    with pytest.raises(ValueError):
        Block(0, 0, 0, 8)


def test_straight_up_timeline():
    bounce = BLOCK.bounce(10248, -4264)
    assert [bounce.position(a) for a in (0, 1, 2, 12, 13, 17, 31)] == [
        (10224, -4264), (10224, -4263), (10224, -4262), (10224, -4255), (10224, -4255), (10224, -4258), (10224, -4288)]
    assert bounce.last_age == 31
    assert bounce.lift(12) == (0.0, 0.0)                      # 蓄力期间没有借速
    assert bounce.lift(13) == (0.0, f32(-40.00008))
    assert bounce.lift(16) == (0.0, f32(-160.00032))
    assert bounce.lift(17) == (0.0, -200.0) == bounce.lift(30)
    assert bounce.full_lift_from == 17
    with pytest.raises(ValueError):
        bounce.position(32)


def test_corner_touch_timeline():
    """从右上角擦一下触发：块朝左下蓄力，再朝右上弹。"""
    bounce = BLOCK.bounce(10275, -4264)
    assert [bounce.position(a) for a in (1, 5, 12, 13, 15, 20, 21)] == [
        (10223, -4263), (10220, -4262), (10216, -4259), (10217, -4259), (10218, -4260), (10223, -4263), (10225, -4265)]
    # 借速的方向是每一步实际走出的位移，所以到顶之后末几位仍在抖
    assert bounce.lift(17) == (f32(125.871826), f32(-108.78139))
    assert bounce.lift(20) == (f32(125.88687), f32(-108.75044))
    assert all(abs(bounce.lift(a)[0] - 125.87) < 0.05 and abs(bounce.lift(a)[1] + 108.78) < 0.08 for a in range(17, bounce.last_age))


def test_mirror_sides_give_mirrored_tracks():
    left, right = BLOCK.bounce(10221, -4264), BLOCK.bounce(10275, -4264)
    assert left.dir == (-right.dir[0], right.dir[1])
    for age in range(0, 13):
        lx, ly = left.position(age)
        rx, ry = right.position(age)
        assert ly == ry and (lx - BLOCK.x) == -(rx - BLOCK.x)
