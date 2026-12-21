"""9 右墙，已发生抓跳、保存 697 之后的局部预测。只用于排序。"""

from fractions import Fraction as F

from ctcl.constants import per_frame, value


def release(y, hold, *, ledge=-2048, boost=40):
    """返回 (首次预计恢复的更新序号或 None, 此前各次检查的脚底 Y)。

    y 为抓跳且撞停的更新之后的位置，hold 含起跳帧。假定仍向右受阻、没有反向速度、
    沿原单向台每次额外上升 boost/60；首次越过即停，不外推到离台之后。
    接近进位边界必须交模拟器。None 仅指模型中四次检查均未达到目标。
    """
    if type(y) not in (int, F) or type(hold) is not int or hold < 1:
        raise ValueError("需要整数或有理数位置、含起跳帧的正整数保持长度")
    if type(ledge) is not int or type(boost) is not int or boost < 0:
        raise ValueError("需要整数台高和非负整数上推速度")
    checks = []
    for j in range(4):
        checks.append(y)
        if y < ledge + F(1, 2):
            return j+1, tuple(checks)
        vy = value("JumpSpeed") + max(0, j+2-hold)*per_frame("Gravity")
        y += (vy-boost)/60
    return None, tuple(checks)
