"""Steadies what the camera reports before the behaviour sees it.

Face detectors jitter by a pixel or two every frame. Left alone, that jitter
looks like movement, so the mirror never believes you're standing still and
never peeks. A light exponential filter removes it. Head direction gets
hysteresis for the same reason: right at the edge of "facing", a noisy yaw
would flip the mirror back and forth.
"""

from __future__ import annotations

from .behavior import Viewer


class ViewerSmoother:
    def __init__(self, alpha: float = 0.35, facing_on: float = 15.0, facing_off: float = 22.0,
                 jump_deg: float = 15.0):
        self.alpha = alpha            # 0..1, higher follows faster
        self.facing_on = facing_on    # |yaw| below this: now facing
        self.facing_off = facing_off  # |yaw| above this: no longer facing
        self.jump_deg = jump_deg      # a bigger jump than this is a different person: don't blend
        self._v: Viewer | None = None

    def reset(self) -> None:
        self._v = None

    def update(self, azimuth: float, distance: float, yaw: float | None = None) -> Viewer:
        prev = self._v
        if prev is None or abs(azimuth - prev.azimuth) > self.jump_deg:
            az, dist = azimuth, distance
            facing = True if yaw is None else abs(yaw) < self.facing_on
        else:
            a = self.alpha
            az = prev.azimuth + a * (azimuth - prev.azimuth)
            dist = prev.distance + a * (distance - prev.distance)
            if yaw is None:
                facing = True
            elif prev.facing:
                facing = abs(yaw) < self.facing_off
            else:
                facing = abs(yaw) < self.facing_on
        self._v = Viewer(az, dist, facing)
        return self._v
