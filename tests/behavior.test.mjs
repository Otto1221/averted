// Same cases as tests/test_behavior.py, run against the browser port.
// node --test tests/
import { test } from "node:test";
import assert from "node:assert/strict";
import { MirrorBrain, MotionLimiter, State } from "../docs/behavior.js";

const DT = 1 / 30;
const run = (brain, v, seconds) => {
  let cmd;
  for (let i = 0; i < Math.floor(seconds / DT); i++) cmd = brain.update(v ? [v] : [], DT);
  return cmd;
};

test("empty room goes home", () => {
  const b = new MirrorBrain();
  const cmd = run(b, null, 3);
  assert.equal(b.state, State.IDLE);
  assert.equal(cmd.pan, 0);
});

test("turns away from viewer", () => {
  const cmd = new MirrorBrain().update([{ azimuth: 20, distance: 1.5 }], DT);
  assert.ok(Math.abs(cmd.pan - 20) >= 30);
  assert.ok(cmd.pan < 20);
});

test("closer means faster and farther", () => {
  const far = new MirrorBrain().update([{ azimuth: 10, distance: 2.8 }], DT);
  const near = new MirrorBrain().update([{ azimuth: 10, distance: 0.6 }], DT);
  assert.ok(near.maxSpeed > far.maxSpeed);
  assert.ok(Math.abs(near.pan - 10) > Math.abs(far.pan - 10));
});

test("still viewer gets a peek, then a flinch", () => {
  const b = new MirrorBrain();
  run(b, { azimuth: 15, distance: 1.2 }, 3.5);
  assert.equal(b.state, State.PEEK);
  const cmd = b.update([{ azimuth: 25, distance: 1.2 }], DT);
  assert.equal(b.state, State.FLINCH);
  assert.ok(cmd.maxSpeed > 300);
});

test("gaze mode: returns when you look away, flinches when you look back", () => {
  const b = new MirrorBrain({ useGaze: true });
  b.update([{ azimuth: 10, distance: 1, facing: true }], DT);
  assert.equal(b.state, State.AVERT);
  const cmd = b.update([{ azimuth: 10, distance: 1, facing: false }], DT);
  assert.equal(b.state, State.RETURN);
  assert.equal(cmd.pan, 10);
  b.update([{ azimuth: 10, distance: 1, facing: true }], DT);
  assert.equal(b.state, State.FLINCH);
});

test("gaze mode never peeks while you stare at it", () => {
  const b = new MirrorBrain({ useGaze: true });
  run(b, { azimuth: 10, distance: 1, facing: true }, 6);
  assert.equal(b.state, State.AVERT);
});

test("motion limiter arrives without overshoot", () => {
  const m = new MotionLimiter(0);
  let peak = 0;
  for (let i = 0; i < 300; i++) peak = Math.max(peak, m.step(60, 90, 300, DT));
  assert.ok(Math.abs(m.position - 60) < 1e-6);
  assert.ok(peak <= 60 + 1e-9);
});
