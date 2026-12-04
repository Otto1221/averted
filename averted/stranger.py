"""The two-mirror version.

Two mirrors stand side by side. With one person in front of them, each mirror
just avoids that person. With two or more, each mirror turns away from the
person closest to it and points at someone else, so the only place you can
see your own face is in the mirror in front of the stranger.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .behavior import Command, Config, MirrorBrain, State, Viewer, bearing


@dataclass
class Person:
    x: float              # metres, left/right along the wall the mirrors stand on
    z: float              # metres out from the wall
    facing: bool = True


class StrangerPair:
    def __init__(self, mirror_xs: tuple[float, float] = (-0.6, 0.6), config: Config | None = None):
        self.mirror_xs = mirror_xs
        self.cfg = config or Config()
        self.brains = [MirrorBrain(self.cfg) for _ in mirror_xs]

    def update(self, people: list[Person], dt: float) -> list[Command]:
        commands: list[Command] = []
        for mx, brain in zip(self.mirror_xs, self.brains):
            viewers = [Viewer(bearing(mx, p.x, p.z), math.hypot(p.x - mx, p.z), p.facing) for p in people]
            cmd = brain.update(viewers, dt)
            if len(people) >= 2:
                own = min(people, key=lambda p: math.hypot(p.x - mx, p.z))
                others = [p for p in people if p is not own]
                stranger = min(others, key=lambda p: math.hypot(p.x - mx, p.z))
                target = bearing(mx, stranger.x, stranger.z)
                limit = self.cfg.max_pan
                cmd = Command(max(-limit, min(limit, target)), 0.0,
                              self.cfg.speed_far, self.cfg.accel, State.STRANGER)
            commands.append(cmd)
        return commands
