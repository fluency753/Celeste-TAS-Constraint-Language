"""1A 第三房：事后开发例。压缩的事件记录和查询参数，不含 TAS。"""
from ctcl.rejoin import Chain, Horizontal, Requirement, releases


# D0: offsets from the chosen recovery in the original route, not absolute edits.
OLD = Chain("回冲", (
    Requirement("冲刺", 1, 1),
    Requirement("Super", 13, 10),
    Requirement("抓跳", 37, 34),
    Requirement("保速恢复", 43, 40),
    Requirement("回冲", 45, 42),
    Requirement("跳", 46, 43),
    Requirement("上冲", 60, 57),
    Requirement("出顶", 72, 66),
))

# Which events to retain is a hypothesis. Check the stock at use, not the exact
# recovery frame. The last two marks are for validation, not for pruning B.
BEFORE_B = Chain(OLD.anchor, OLD.needs[:3])
USE = Chain(OLD.anchor, BEFORE_B.needs + (Requirement("有冲并上冲", 60, 57), OLD.needs[-1]))


def windows(anchor):
    """Inclusive input indices for an aligned suffix."""
    super_at, grip, jump, dash = (anchor+OLD.needs[i].inputs for i in (1, 2, 5, 6))
    return (super_at+1, grip-1), (jump, dash-1)


def example(width=2):
    """R1b specimen. B is conditional on the observed result of the first A proposal."""
    (a, end_a), (b, end_b) = windows(50)
    start = Horizontal(164, -.301300048828125, 260)
    grip = Horizontal(242, .17561125755310059, 160.33309936523438)
    choices = releases(start, end_a-a+1, grip, width)
    first = [(a+o.edit.offset, o.end) for o in choices if o.edit.width == width]
    if width != 2:
        return first, None  # Do not borrow a different launch measurement.
    launch = (Horizontal(249, .4722423553466797, 127.50016784667969),
              Horizontal(248, .2500169277191162, 54.16677474975586))
    dash = Horizontal(269, .03895699977874756, 90)
    second = releases(None, end_b-b+1, dash, 4, launch=launch)
    return first, [(b+o.edit.offset, o.edit.width, o.end) for o in second if o.edit.width]
