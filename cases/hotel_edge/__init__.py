"""3A development case: one-way edge followed by a left wall in the next room.

Only fixed movement branches, not general collision or transition rules.
The launch, support, next-room mapping and wall assumptions must be rechecked
when the platform, ability state, friction or timing changes.
"""
from dataclasses import dataclass
from itertools import product

from ctcl.crossing import Platform
from ctcl.edge_step import at_top
from ctcl.rejoin import Horizontal


@dataclass(frozen=True)
class Corridor:
    start: Horizontal
    ledge: Platform
    wall: int  # Smallest allowed integer player center in the next room.
    steps: int

    def approach(self, moves, down):
        """Through the potential crossing, including its last movement."""
        moves = tuple(moves)
        if len(moves) != self.steps or any(m not in (-1, 0) for m in moves):
            raise ValueError("expected left or neutral through the platform")
        return at_top(self.ledge, self.start.coast(moves[:-1]), self.ledge.top, moves[-1], down)

    def passing(self):
        """Map each distinct approach to its observed-branch projection."""
        for moves in product((0, -1), repeat=self.steps):
            result = self.approach(moves, True)
            if not result.supported and not result.overlaps_after:
                yield moves, result.horizontal

    def transfer(self, after_edge, tail):
        """Assume a clear downward transition with the same exit and zero remainder."""
        if len(tail) != 3:
            raise ValueError("expected three horizontal choices before the room boundary")
        end = after_edge.coast(tail)
        return Horizontal(end.pixel, 0, round(end.speed))

    def wall_step(self, entry, deadline=8):
        """First attempt to walk through the wall, not merely reach adjacency."""
        if type(deadline) is not int or deadline < 1 or entry.pixel < self.wall:
            raise ValueError("invalid wall window")
        x = entry
        for n in range(1, deadline+1):
            x = x.coast((-1,))
            if x.pixel < self.wall:
                return n
        return None


HOTEL = Corridor(Horizontal(4087, .32486534, -205.33302), Platform("ledge", 4040, 4056, -144), 4044, 12)
