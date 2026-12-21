"""把契约的预测和模拟结果逐帧逐位比较。"""

from ctcl.float32 import f32

FIELDS = ("x", "y", "vx", "vy", "state")


def first_difference(pred: dict, got: dict):
    """相同返回 None；否则返回 (类别, 帧, 字段, 预测值, 实际值)。

    类别 "环境"：模拟器中途停下或发生了事件，说明用例出了契约的适用范围（例如碰到了东西），不算契约的反例。
    类别 "数值"：帧数相同、没有事件，但某一帧某个量不同。这才是契约的反例。
    """
    if got.get("stop") != "done" or got.get("events"):
        return ("环境", None, "stop", "done", [got.get("stop"), (got.get("events") or [])[:2]])
    if len(got["rows"]) != len(pred["rows"]):
        return ("环境", None, "帧数", len(pred["rows"]), len(got["rows"]))
    for i, (p, g) in enumerate(zip(pred["rows"], got["rows"])):
        for k in range(4):
            if g[k] is None or f32(g[k]) != p[k]:
                return ("数值", i, FIELDS[k], p[k], g[k])
        if g[4] != p[4]:
            return ("数值", i, "state", p[4], g[4])
    for axis in (0, 1):
        if got["end"]["pos"][axis] != pred["end"]["pos"][axis]:
            return ("数值", len(pred["rows"]) - 1, "整数位置", pred["end"]["pos"], got["end"]["pos"])
        if f32(got["end"]["counter"][axis]) != pred["end"]["counter"][axis]:
            return ("数值", len(pred["rows"]) - 1, "余量", pred["end"]["counter"], got["end"]["counter"])
    return None
