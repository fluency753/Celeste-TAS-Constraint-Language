"""An exposed two-dash branch. Translation assumptions, not collision physics."""
from math import sqrt

from ctcl.constants import value
from ctcl.float32 import approach, f32, per_frame
from ctcl.physics import move_axis
from ctcl.rejoin import Horizontal


def reads(*, left=976, right=984, top=24, corner=1120, from_launch=1124.9993-1015.7778):
    d = float(value("DashSpeed"))/60/sqrt(2)
    # The launch and the refilled dash exist only because the first shelf is reached
    # on the tenth move. All four contact reads are needed for that.
    landing = ["jump","second_dash"]
    def gate(name,at,axis,low,high,shift,depends,source,provides=landing):
        return dict(name=name,at=at,axis=axis,pixels=[low,high],shift=shift,
                    depends=depends,source=source,provides=provides)
    return [
        gate("above",85,"y",None,top,9*d,["diagonal"],"ninth free move; feet not yet below the top"),
        gate("right",85,"x",right+4,None,-9*d,["diagonal"],"approach from the right without earlier overlap"),
        gate("cross",86,"y",top+1,None,10*d,["diagonal"],"tenth move before vertical collision"),
        gate("land",86,"x",left+4,right+3,-10*d,["diagonal"],"clear left wall and overlap shelf"),
        gate("corner",117,"x",corner+4,None,from_launch,["diagonal","jump","second_dash"],
             "conditional horizontal displacement measured on the original through the second dash", []),
    ]


def horizontal(pixel,counter,speed,moves):
    """Assume no intervening impulse, wall retention, wind or forced direction."""
    return Horizontal(pixel,counter,speed).coast(moves)


def vertical(pixel,counter,speed,cap,down):
    """Fast descent only, without obstacles or wall slide. Verify against replay."""
    normal, fast = float(value("MaxFall")),float(value("FastMaxFall"))
    if type(pixel) is not int or not -.5<=counter<=.5 or not normal<=cap<=fast or not normal<=speed<=fast:
        raise ValueError("expected measured fast descent")
    speed,cap,counter = map(f32,(speed,cap,counter))
    for bit in down:
        if type(bit) is not bool:
            raise ValueError("expected down flags")
        cap = approach(cap, fast if bit else normal, per_frame(float(value("FastMaxAccel"))))
        speed = approach(speed,cap,per_frame(float(value("Gravity"))))
        pixel,counter = move_axis(pixel,counter,speed)
    return pixel,counter,speed
