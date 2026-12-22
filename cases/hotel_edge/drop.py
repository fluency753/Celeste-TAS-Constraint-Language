"""Two consecutive edge requirements. All conditional on the specified trajectory.

The measured Y at the first shelf and dissipation on it are case assumptions.
No earlier horizontal contact, vertical assist or change of movement ability is
modelled. Simulate if the first shelf still supports the player after moving.
"""
from dataclasses import dataclass
from itertools import product

from ctcl.constants import value
from ctcl.crossing import Platform
from ctcl.float32 import approach, f32, per_frame
from ctcl.physics import move_axis
from ctcl.rejoin import Horizontal


@dataclass(frozen=True)
class Descent:
    start: Horizontal
    shelf: Platform
    lower: Platform
    bottom: int
    counter_y: float
    speed_y: float

    def vertical(self, supported):
        """After input 53, before allowing any collision on the lower shelf."""
        y, c, v = self.shelf.top, f32(self.counter_y), f32(self.speed_y)
        cap = float(value("MaxFall"))
        output = {}
        for i in range(54, 70):
            if i >= 55 and v >= value("MaxFall"):
                cap = approach(cap, float(value("FastMaxFall")), per_frame(float(value("FastMaxAccel"))))
            if i != 54 or not supported:
                v = approach(v, cap, per_frame(float(value("Gravity"))))
            y, c = move_axis(y, c, v)
            output[i] = y, c, v
        return output

    def crossing(self, supported):
        trace = self.vertical(supported)
        return next(i for i, (y, _, _) in trace.items() if y > self.lower.top)

    def predict(self, moves, resume):
        """Fixed i38..53 left/neutral; neutral i54. Resume left at i55..69 or never."""
        if (len(moves) != 16 or any(m not in (0,-1) for m in moves)
                or type(resume) is not int or not 55 <= resume <= 70):
            raise ValueError("outside the two-edge timing domain")
        x = self.start.coast(moves)
        supported = self.shelf.overlaps(x.pixel)
        out = dict(x53=x.pixel, rx53=x.counter, vx53=x.speed, ground=supported,
                   vertical=None, cross=None, hit=None, exit=None)
        if supported:
            vx = approach(x.speed, 0, per_frame(float(value("RunAccel"))))
            px, cx = move_axis(x.pixel, x.counter, vx)
            x = Horizontal(px, cx, vx)
            if self.shelf.overlaps(x.pixel):
                return out
        else:
            x = x.coast([0])
        trace = self.vertical(supported)
        at = next(i for i, (y, _, _) in trace.items() if y > self.lower.top)
        x = x.coast([-int(i >= resume) for i in range(55, at+1)])
        hit = self.lower.overlaps(x.pixel)
        vertical = trace[69][0] > self.bottom
        return dict(out, vertical=vertical, cross=at, hit=hit, x_cross=x.pixel,
                    rx_cross=x.counter, exit=vertical and not hit)

    def conflict(self):
        """Best rightmost center after passing LEFT of the upper shelf."""
        cross = self.crossing(False)
        later = (0,)*(cross-53)
        count = pass_right = pass_left = 0
        best = None
        for moves in product((0,-1), repeat=16):
            x = self.start.coast(moves)
            if x.pixel > self.shelf.left-4:
                continue
            count += 1
            y = x.coast(later)
            pass_right += y.pixel >= self.lower.right+4
            # Continuing left gives the other extreme; check both sides.
            far_left = x.coast((-1,)*len(later))
            pass_left += far_left.pixel <= self.lower.left-4
            if best is None or y.pixel+y.counter > best.pixel+best.counter:
                best = y
        return dict(eligible=count, right=pass_right, left_relaxed=pass_left, at=cross,
                    rightmost=best, required=self.lower.right+4)


DESCENT = Descent(Horizontal(4174, .20554495, -347.66663),
                  Platform("upper",4096,4112,-184), Platform("lower",4040,4056,-144),
                  -132, .4191885, 150.0005)


if __name__ == "__main__":
    for support in (True, False):
        rows = DESCENT.vertical(support)
        print("上台支撑:", support, "下台检查:", DESCENT.crossing(support),
              "i69 脚底（不计下台碰撞）:", rows[69][0]+rows[69][1])
    print("条件模型，非游戏证明：", DESCENT.conflict())
