"""D1 的持跳扩域。只把普通空中相对满跳多下落的距离传给原高度查询。"""

from ctcl.physics import JUMP_SPEED, VAR_JUMP_TIME, air_step_y


def drop(link, held):
    """held 含二跳当步。假设跳起后无碰撞、无强制跳、无快速下落。"""
    duration = link.steps-link.jump+1
    if type(held) is not int or not 1 <= held <= duration:
        raise ValueError("持跳长度超出二跳至斜冲之间的更新数")
    vy, timer = JUMP_SPEED, VAR_JUMP_TIME
    loss = 0.0
    for i in range(2, duration+1):
        vy, timer = air_step_y(vy, i <= held, False, timer, JUMP_SPEED)
        loss += (vy-JUMP_SPEED)/60
    fall = max(0, duration-12)
    return loss-15*fall*(fall+1)/120


def shorter(link, approach, suffix, held):
    """沿用 Link 生成器，只把二跳余下的保持改成向右。"""
    drop(link, held)
    keys = link.apply(approach, suffix)
    at = len(approach)+3+link.jump
    duration = link.steps-link.jump+1
    return keys[:at+held]+("R",)*(duration-held)+keys[at+duration:]
