"""Test a short counter-steer after a wall stop. No prediction of collisions."""
from itertools import product

from ctcl.rejoin import Horizontal


def neutralize(limit=4):
    """From rest, oppose left retention then return to zero speed and remainder."""
    if type(limit) is not int or not 1 <= limit <= 4:
        raise ValueError("expected one to four updates")
    for n in range(1, limit+1):
        for tail in sorted(product((0, -1), repeat=n-1), key=lambda row: row.count(-1)):
            pattern = (1,)+tail
            trace = [Horizontal(0, 0, 0)]
            for m in pattern:
                trace.append(trace[-1].coast((m,)))
            if trace[-1] == trace[0] and all(p.pixel == 0 for p in trace):
                return pattern, tuple(trace)
    return None


if __name__ == "__main__":
    choices, states = neutralize()
    print("从撞左墙的下一次更新起；假设能抵消保速、没有再次碰撞。")
    for n, (choice, state) in enumerate(zip(choices, states[1:]), 1):
        print(f"{n}: {('空', '右', '左')[choice]}  VX={state.speed:+.5f}  X余量={state.counter:+.6f}")
