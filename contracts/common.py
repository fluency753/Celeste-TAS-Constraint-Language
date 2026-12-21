"""契约共用的数据形状。

一个"用例"（case）是一个字典：
    set     起点要改写的玩家字段（字段名同模拟器给出的 player 字段）
    inputs  逐帧按键，每帧一个字符串，如 "R"、"R,J"、""
    site    用哪个场地（由提供模拟结果的一方定义）
    meta    生成时记下的参数，报告里用
一条"预测"是一个字典：
    rows    每帧 (x, y, vx, vy, 状态名)
    end     结束时的整数位置和余量 {"pos": [x, y], "counter": [cx, cy]}
"""

from ctcl.physics import move_axis, shown

# 所有契约共同的适用范围。阶段 1 的盲测发现原先漏写了前四条（见 results/phase1/blind_reveal.md）。
COMMON_DOMAIN = [
    "游戏按正常速度运行：没有慢动作（时间倍率为 1），没有打开暂停菜单",
    "这段时间里角色没有死亡（死亡那一帧速度会被清零）",
    "没有碰到房间边界（那一侧没有相邻房间时，碰到边界横速清零，而且不留保速）",
    "脚下不是正在运动的块（从运动的块上离开时，会换上块的速度）",
    "不是太空房间（那里最大横速和重力都乘 0.6）",
]

# 每个用例都先把这些字段清干净，避免起始快照里残留的计时器影响结果
CLEAN = {
    "varJumpTimer": 0.0, "varJumpSpeed": 0.0, "AutoJump": False, "AutoJumpTimer": 0.0,
    "jumpGraceTimer": 0.0, "dashCooldownTimer": 0.0, "dashRefillCooldownTimer": 0.0, "dashAttackTimer": 0.0,
    "wallSpeedRetentionTimer": 0.0, "wallSpeedRetained": 0.0, "wallBoostTimer": 0.0, "wallSlideTimer": 1.2,
    "forceMoveXTimer": 0.0, "hopWaitX": 0, "maxFall": 160.0, "Stamina": 110.0, "Dashes": 1,
    "liftSpeedTimer": 0.0, "launched": False,
}


def start_fields(x: int, y: int, cx: float, cy: float, vx: float, vy: float, **more) -> dict:
    fields = dict(CLEAN)
    fields.update({"Position": [x, y], "movementCounter": [cx, cy], "Speed": [vx, vy]})
    fields.update(more)
    return fields


def keys_of(frame_input: str) -> set:
    return set(k for k in frame_input.split(",") if k)


def move_x_of(frame_input: str) -> int:
    k = keys_of(frame_input)
    return ("R" in k) - ("L" in k)


class Body:
    """预测时用的小状态：两个轴各自的整数位置和余量。"""

    def __init__(self, fields: dict):
        self.x, self.y = fields["Position"]
        self.cx, self.cy = fields["movementCounter"]

    def move(self, vx: float, vy: float):
        self.x, self.cx = move_axis(self.x, self.cx, vx)
        self.y, self.cy = move_axis(self.y, self.cy, vy)

    def row(self, vx: float, vy: float, state: str):
        return (shown(self.x, self.cx), shown(self.y, self.cy), vx, vy, state)

    def end(self):
        return {"pos": [self.x, self.y], "counter": [self.cx, self.cy]}


def inside(rows, site_air: dict, margin_x: float = 8.0, margin_top: float = 16.0, margin_bottom: float = 6.0) -> bool:
    """预测的整条轨迹（连同碰撞箱）是否都在空矩形里。碰撞箱宽 8、高 11，位置是脚底中点。"""
    x0, y0 = site_air["x0"], site_air["y0"]
    x1, y1 = x0 + site_air["w"], y0 + site_air["h"]
    return all(x0 + margin_x <= r[0] <= x1 - margin_x and y0 + margin_top <= r[1] <= y1 - margin_bottom for r in rows)
