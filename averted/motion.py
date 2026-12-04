"""Turns a target angle into smooth motion.

The behaviour decides *where* to point and *how urgently*. This decides the
actual path: accelerate, cruise, then slow down before arriving, so the mirror
eases in like it is hesitating instead of snapping like a machine. A flinch is
the same profile with a huge acceleration limit.
"""

from __future__ import annotations

import math


class MotionLimiter:
    """Velocity- and acceleration-limited follower for one axis."""

    def __init__(self, position: float = 0.0):
        self.position = position
        self.velocity = 0.0

    def step(self, target: float, max_speed: float, max_accel: float, dt: float) -> float:
        if dt <= 0:
            return self.position
        error = target - self.position
        # Fastest speed from which we can still stop at the target.
        stop_speed = math.sqrt(2.0 * max_accel * abs(error))
        desired = math.copysign(min(max_speed, stop_speed), error) if error else 0.0

        dv = desired - self.velocity
        max_dv = max_accel * dt
        self.velocity += max(-max_dv, min(max_dv, dv))

        new_pos = self.position + self.velocity * dt
        # Don't overshoot on the last step.
        if (target - self.position) * (target - new_pos) < 0:
            new_pos = target
            self.velocity = 0.0
        self.position = new_pos
        return self.position
