// JavaScript port of averted/behavior.py and averted/motion.py for the browser demo.
// Keep the two in sync; tests/behavior.test.mjs checks the same cases as the Python tests.

export const State = Object.freeze({
  IDLE: "idle", AVERT: "avert", PEEK: "peek", FLINCH: "flinch", RETURN: "return",
});

export const defaultConfig = () => ({
  homePan: 0, maxPan: 70,
  near: 0.5, far: 3.0,
  avertOffsetFar: 30, avertOffsetNear: 70, shyTilt: -12,
  speedFar: 35, speedNear: 220, accel: 400,
  peekSpeed: 18, peekAccel: 40,
  flinchSpeed: 450, flinchAccel: 4000, flinchHold: 0.7,
  returnSpeed: 25, idleSpeed: 12,
  stillTime: 3.0, stillTolDeg: 3.0, stillTolM: 0.10, emptyTimeout: 2.5,
  useGaze: false,
});

const clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
const lerp = (a, b, t) => a + (b - a) * t;

export class MirrorBrain {
  constructor(config = {}) {
    this.cfg = { ...defaultConfig(), ...config };
    this.state = State.IDLE;
    this.last = null;
    this.stillTimer = 0;
    this.emptyTimer = 0;
    this.flinchTimer = 0;
    this.side = 0;
    this.switched = false;
    this.lastCmd = { pan: this.cfg.homePan, tilt: 0, maxSpeed: this.cfg.idleSpeed, maxAccel: this.cfg.accel, state: State.IDLE };
  }

  closeness(v) {
    const c = this.cfg;
    return clamp((c.far - v.distance) / (c.far - c.near), 0, 1);
  }

  awayFrom(v) {
    const c = this.cfg;
    const offset = lerp(c.avertOffsetFar, c.avertOffsetNear, this.closeness(v));
    if (this.side === 0) this.side = v.azimuth >= 0 ? 1 : -1;
    let target = clamp(v.azimuth - this.side * offset, -c.maxPan, c.maxPan);
    if (Math.abs(target - v.azimuth) < c.avertOffsetFar) {
      this.side = -this.side;
      this.switched = true;
      target = clamp(v.azimuth - this.side * offset, -c.maxPan, c.maxPan);
    }
    return target;
  }

  cmd(pan, tilt, maxSpeed, maxAccel) {
    const c = this.cfg;
    this.lastCmd = { pan: clamp(pan, -c.maxPan, c.maxPan), tilt, maxSpeed, maxAccel, state: this.state };
    return this.lastCmd;
  }

  // viewers: [{azimuth (deg), distance (m), facing (bool)}]
  update(viewers, dt) {
    const c = this.cfg;
    if (!viewers.length) {
      this.emptyTimer += dt;
      this.last = null;
      this.stillTimer = 0;
      if (this.emptyTimer >= c.emptyTimeout) {
        this.state = State.IDLE;
        this.side = 0;
        return this.cmd(c.homePan, 0, c.idleSpeed, c.accel);
      }
      const h = this.lastCmd;
      return this.cmd(h.pan, h.tilt, h.maxSpeed, h.maxAccel);
    }

    this.emptyTimer = 0;
    const v = viewers.reduce((a, b) => (b.distance < a.distance ? b : a));
    const facing = v.facing !== false;
    const near = this.closeness(v);

    // "Still" means staying inside a small zone around where you stopped.
    const anchor = this.last;
    const moved = !!anchor && (Math.abs(v.azimuth - anchor.azimuth) > c.stillTolDeg ||
                               Math.abs(v.distance - anchor.distance) > c.stillTolM);
    if (!anchor || moved) {
      this.last = v;
      this.stillTimer = 0;
    } else {
      this.stillTimer += dt;
    }

    const tiltAway = c.shyTilt * near;

    if (this.state === State.FLINCH && this.flinchTimer < c.flinchHold) {
      this.flinchTimer += dt;
      return this.cmd(this.awayFrom(v), tiltAway, c.flinchSpeed, c.flinchAccel);
    }

    if (c.useGaze && !facing) {
      this.state = State.RETURN;
      return this.cmd(v.azimuth, 0, c.returnSpeed, c.peekAccel);
    }

    const caught = (this.state === State.PEEK && moved) || (this.state === State.RETURN && facing);
    if (caught) {
      this.state = State.FLINCH;
      this.flinchTimer = 0;
      this.stillTimer = 0;
      return this.cmd(this.awayFrom(v), tiltAway, c.flinchSpeed, c.flinchAccel);
    }

    if (!c.useGaze && this.stillTimer >= c.stillTime) {
      this.state = State.PEEK;
      return this.cmd(v.azimuth, 0, c.peekSpeed, c.peekAccel);
    }

    this.state = State.AVERT;
    this.switched = false;
    const target = this.awayFrom(v);
    if (this.switched) {
      this.state = State.FLINCH;
      this.flinchTimer = 0;
      return this.cmd(target, tiltAway, c.flinchSpeed, c.flinchAccel);
    }
    return this.cmd(target, tiltAway, lerp(c.speedFar, c.speedNear, near), c.accel);
  }
}

export class MotionLimiter {
  constructor(position = 0) {
    this.position = position;
    this.velocity = 0;
  }

  step(target, maxSpeed, maxAccel, dt) {
    if (dt <= 0) return this.position;
    const error = target - this.position;
    const stopSpeed = Math.sqrt(2 * maxAccel * Math.abs(error));
    const desired = error ? Math.sign(error) * Math.min(maxSpeed, stopSpeed) : 0;
    const dv = desired - this.velocity;
    const maxDv = maxAccel * dt;
    this.velocity += clamp(dv, -maxDv, maxDv);
    let next = this.position + this.velocity * dt;
    if ((target - this.position) * (target - next) < 0) {
      next = target;
      this.velocity = 0;
    }
    this.position = next;
    return next;
  }
}
