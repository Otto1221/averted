"""How the mirror decides where to point.

This file is the piece. Everything else (cameras, servos, the browser demo)
just feeds it viewers and carries out the angle it asks for.

Angles are in degrees. 0 means the mirror faces straight out into the room.
A viewer's ``azimuth`` is their bearing from the mirror, positive to the
mirror's right. Pointing the mirror at a viewer's azimuth means they see
themselves; pointing it anywhere else means they don't.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum


class State(str, Enum):
    IDLE = "idle"        # nobody around, drifting back to face the room
    AVERT = "avert"      # someone is there, turn away from them
    PEEK = "peek"        # they've been still a while, creep back toward them
    FLINCH = "flinch"    # they moved (or looked) while it was peeking, snap away
    RETURN = "return"    # gaze mode only: they looked away, so it drifts back
    STRANGER = "stranger"  # two-mirror mode: pointed at someone else instead


@dataclass
class Viewer:
    azimuth: float          # deg, bearing from the mirror, + is to the mirror's right
    distance: float         # metres from the mirror
    facing: bool = True     # is their head pointed at the mirror (gaze mode only)


@dataclass
class Config:
    home_pan: float = 0.0
    max_pan: float = 70.0           # mechanical limit of the mount

    near: float = 0.5               # m, at or closer than this the mirror is at its most extreme
    far: float = 3.0                # m, beyond this a viewer barely registers

    avert_offset_far: float = 30.0  # how far past the viewer it turns when they're far away
    avert_offset_near: float = 70.0 # ...and when they're close
    shy_tilt: float = -12.0         # it also dips down a little when someone is close

    speed_far: float = 35.0         # deg/s when the viewer is far
    speed_near: float = 220.0       # deg/s when the viewer is close
    accel: float = 400.0            # deg/s^2 for ordinary moves
    peek_speed: float = 18.0        # creeping back is slow on purpose
    peek_accel: float = 40.0
    flinch_speed: float = 450.0
    flinch_accel: float = 4000.0
    flinch_hold: float = 0.7        # s, how long it commits to a flinch
    return_speed: float = 25.0      # gaze mode: drifting back while you look away
    idle_speed: float = 12.0

    still_time: float = 3.0         # s of stillness before it starts to peek
    still_tol_deg: float = 3.0      # staying within this many degrees of where you stopped counts as still
    still_tol_m: float = 0.10       # ...and within this many metres
    empty_timeout: float = 2.5      # s with no one before it gives up and goes home

    use_gaze: bool = False          # class build: face position only. Grant build: head pose too.


@dataclass
class Command:
    pan: float
    tilt: float
    max_speed: float
    max_accel: float
    state: State


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


class MirrorBrain:
    """One mirror's behaviour. Call ``update`` once per camera frame."""

    def __init__(self, config: Config | None = None):
        self.cfg = config or Config()
        self.state = State.IDLE
        self._last: Viewer | None = None
        self._still_timer = 0.0
        self._empty_timer = 0.0
        self._flinch_timer = 0.0
        self._side = 0.0          # which side of the viewer it hides on (+1 / -1, 0 = not chosen)
        self._switched = False    # set when it has to swing past the viewer to the other side
        self._last_cmd = Command(self.cfg.home_pan, 0.0, self.cfg.idle_speed, self.cfg.accel, State.IDLE)

    # -- helpers -----------------------------------------------------------

    def closeness(self, v: Viewer) -> float:
        """0 when the viewer is far away, 1 when they are right up against it."""
        c = self.cfg
        return _clamp((c.far - v.distance) / (c.far - c.near), 0.0, 1.0)

    def away_from(self, v: Viewer) -> float:
        """A pan angle that keeps the mirror pointed away from this viewer.

        It stays on the same side of the viewer as long as it can. Switching
        sides means swinging past the viewer's face, so it only does that when
        the mount's limit leaves it too close to them.
        """
        c = self.cfg
        offset = _lerp(c.avert_offset_far, c.avert_offset_near, self.closeness(v))
        if self._side == 0.0:
            self._side = 1.0 if v.azimuth >= 0 else -1.0
        target = _clamp(v.azimuth - self._side * offset, -c.max_pan, c.max_pan)
        if abs(target - v.azimuth) < c.avert_offset_far:
            self._side = -self._side
            self._switched = True
            target = _clamp(v.azimuth - self._side * offset, -c.max_pan, c.max_pan)
        return target

    def _cmd(self, pan: float, tilt: float, speed: float, accel: float) -> Command:
        c = self.cfg
        cmd = Command(_clamp(pan, -c.max_pan, c.max_pan), tilt, speed, accel, self.state)
        self._last_cmd = cmd
        return cmd

    # -- main loop -----------------------------------------------------------

    def update(self, viewers: list[Viewer], dt: float) -> Command:
        c = self.cfg

        if not viewers:
            self._empty_timer += dt
            self._last = None
            self._still_timer = 0.0
            if self._empty_timer >= c.empty_timeout:
                self.state = State.IDLE
                self._side = 0.0
                return self._cmd(c.home_pan, 0.0, c.idle_speed, c.accel)
            # Somebody might just have stepped out of frame. Hold still for a moment.
            hold = self._last_cmd
            return self._cmd(hold.pan, hold.tilt, hold.max_speed, hold.max_accel)

        self._empty_timer = 0.0
        v = min(viewers, key=lambda x: x.distance)   # the closest person is the one it avoids
        near = self.closeness(v)

        # "Still" means staying inside a small zone around where you stopped.
        # That ignores detector jitter and doesn't depend on the frame rate.
        anchor = self._last
        moved = anchor is not None and (abs(v.azimuth - anchor.azimuth) > c.still_tol_deg
                                        or abs(v.distance - anchor.distance) > c.still_tol_m)
        if anchor is None or moved:
            self._last = v
            self._still_timer = 0.0
        else:
            self._still_timer += dt

        tilt_away = c.shy_tilt * near

        # A flinch, once started, finishes.
        if self.state == State.FLINCH and self._flinch_timer < c.flinch_hold:
            self._flinch_timer += dt
            return self._cmd(self.away_from(v), tilt_away, c.flinch_speed, c.flinch_accel)

        if c.use_gaze and not v.facing:
            # They looked away. Come back to them, so the only way to see
            # themselves is out of the corner of their eye.
            self.state = State.RETURN
            return self._cmd(v.azimuth, 0.0, c.return_speed, c.peek_accel)

        # Caught: they moved while it was peeking, or looked back at it while it was returning.
        caught = (self.state == State.PEEK and moved) or (self.state == State.RETURN and v.facing)
        if caught:
            self.state = State.FLINCH
            self._flinch_timer = 0.0
            self._still_timer = 0.0
            return self._cmd(self.away_from(v), tilt_away, c.flinch_speed, c.flinch_accel)

        # Peeking only happens in the class build. In gaze mode, looking away is the
        # only way to get it to come back.
        if not c.use_gaze and self._still_timer >= c.still_time:
            self.state = State.PEEK
            return self._cmd(v.azimuth, 0.0, c.peek_speed, c.peek_accel)

        self.state = State.AVERT
        self._switched = False
        target = self.away_from(v)
        if self._switched:
            # Crossing in front of someone's face: get it over with.
            self.state = State.FLINCH
            self._flinch_timer = 0.0
            return self._cmd(target, tilt_away, c.flinch_speed, c.flinch_accel)
        speed = _lerp(c.speed_far, c.speed_near, near)
        return self._cmd(target, tilt_away, speed, c.accel)


def bearing(mirror_x: float, x: float, z: float) -> float:
    """Bearing in degrees from a mirror at (mirror_x, 0) facing +z to a point (x, z)."""
    return math.degrees(math.atan2(x - mirror_x, z))
