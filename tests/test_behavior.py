import math

import numpy as np
import pytest

from averted.behavior import Config, MirrorBrain, State, Viewer, bearing
from averted.motion import MotionLimiter
from averted.protocol import decode, encode
from averted.stranger import Person, StrangerPair

DT = 1 / 30


def run(brain, viewer, seconds):
    cmd = None
    for _ in range(int(seconds / DT)):
        cmd = brain.update([viewer] if viewer else [], DT)
    return cmd


def test_empty_room_goes_home():
    brain = MirrorBrain()
    cmd = run(brain, None, 3.0)
    assert brain.state == State.IDLE
    assert cmd.pan == 0.0


def test_turns_away_from_viewer():
    brain = MirrorBrain()
    cmd = brain.update([Viewer(azimuth=20, distance=1.5)], DT)
    assert brain.state == State.AVERT
    # It must not point at the viewer, and must end up on the other side.
    assert abs(cmd.pan - 20) >= 30
    assert cmd.pan < 20


def test_closer_means_faster_and_farther():
    far = MirrorBrain().update([Viewer(10, 2.8)], DT)
    near = MirrorBrain().update([Viewer(10, 0.6)], DT)
    assert near.max_speed > far.max_speed
    assert abs(near.pan - 10) > abs(far.pan - 10)


def test_respects_mechanical_limit():
    cfg = Config(max_pan=70)
    for az in (-80, -60, 0, 60, 80):
        cmd = MirrorBrain(cfg).update([Viewer(az, 0.5)], DT)
        assert -70 <= cmd.pan <= 70


def test_still_viewer_gets_a_peek_then_a_flinch():
    brain = MirrorBrain()
    v = Viewer(15, 1.2)
    run(brain, v, 3.5)
    assert brain.state == State.PEEK
    cmd = brain.update([Viewer(25, 1.2)], DT)        # they shift
    assert brain.state == State.FLINCH
    assert cmd.max_speed > 300
    assert abs(cmd.pan - 25) >= 30


def test_flinch_finishes_before_peeking_again():
    brain = MirrorBrain()
    run(brain, Viewer(15, 1.2), 3.5)
    brain.update([Viewer(25, 1.2)], DT)
    run(brain, Viewer(25, 1.2), 0.5)
    assert brain.state == State.FLINCH


def test_closest_person_is_the_one_avoided():
    brain = MirrorBrain()
    cmd = brain.update([Viewer(-30, 2.5), Viewer(30, 0.8)], DT)
    assert cmd.pan < 30 - 30


def test_gaze_mode_returns_when_you_look_away_and_flinches_when_you_look_back():
    brain = MirrorBrain(Config(use_gaze=True))
    brain.update([Viewer(10, 1.0, facing=True)], DT)
    assert brain.state == State.AVERT
    cmd = brain.update([Viewer(10, 1.0, facing=False)], DT)
    assert brain.state == State.RETURN
    assert cmd.pan == pytest.approx(10)
    brain.update([Viewer(10, 1.0, facing=True)], DT)
    assert brain.state == State.FLINCH


def test_gaze_mode_never_peeks_while_you_stare_at_it():
    brain = MirrorBrain(Config(use_gaze=True))
    run(brain, Viewer(10, 1.0, facing=True), 6.0)
    assert brain.state == State.AVERT


def test_motion_limiter_respects_speed_and_arrives():
    m = MotionLimiter(0.0)
    prev = 0.0
    for _ in range(300):
        pos = m.step(60.0, max_speed=90.0, max_accel=300.0, dt=DT)
        assert abs(pos - prev) <= 90.0 * DT + 1e-9
        prev = pos
    assert m.position == pytest.approx(60.0, abs=1e-6)
    assert m.velocity == pytest.approx(0.0, abs=1e-6)


def test_motion_limiter_never_overshoots():
    m = MotionLimiter(0.0)
    peak = 0.0
    for _ in range(300):
        peak = max(peak, m.step(10.0, 500.0, 5000.0, DT))
    assert peak <= 10.0 + 1e-9


def test_protocol_round_trip_and_clamp():
    assert decode(encode(-42.46, 7.04)) == (-42.5, 7.0)
    assert decode(encode(500, -500)) == (90.0, -45.0)
    assert decode(b"<12.0,3") is None
    assert decode("garbage") is None


def test_bearing():
    assert bearing(0, 0, 1) == pytest.approx(0)
    assert bearing(0, 1, 1) == pytest.approx(45)
    assert bearing(1, 0, 1) == pytest.approx(-45)


def test_stranger_mode_points_each_mirror_at_the_other_person():
    pair = StrangerPair((-0.6, 0.6))
    a = Person(-0.6, 1.0)
    b = Person(0.6, 1.0)
    cmds = pair.update([a, b], DT)
    assert cmds[0].state == State.STRANGER
    assert cmds[0].pan == pytest.approx(bearing(-0.6, b.x, b.z))
    assert cmds[1].pan == pytest.approx(bearing(0.6, a.x, a.z))


def test_stranger_mode_with_one_person_just_avoids():
    pair = StrangerPair((-0.6, 0.6))
    cmds = pair.update([Person(0.0, 1.0)], DT)
    for mx, cmd in zip((-0.6, 0.6), cmds):
        assert cmd.state == State.AVERT
        assert abs(cmd.pan - bearing(mx, 0.0, 1.0)) >= 30


def test_head_pose_recovers_known_yaw():
    cv2 = pytest.importorskip("cv2")
    from averted.headpose import FACE_MODEL, camera_matrix, head_yaw_pitch, is_facing

    w, h = 1280, 720
    K = camera_matrix(w, h)
    for true_yaw in (-40, -15, 0, 15, 40):
        # Face 1 m in front of the camera, facing it, then turned by true_yaw.
        # 180 deg about x: model +y (up) -> camera -y, model +z (out of face) -> camera -z.
        face_to_cam = np.diag([1.0, -1.0, -1.0])
        yaw_r = math.radians(true_yaw)
        Ry = np.array([[math.cos(yaw_r), 0, math.sin(yaw_r)], [0, 1, 0], [-math.sin(yaw_r), 0, math.cos(yaw_r)]])
        R = Ry @ face_to_cam
        rvec, _ = cv2.Rodrigues(R)
        pts, _ = cv2.projectPoints(FACE_MODEL, rvec, np.array([0, 0, 1000.0]), K, None)
        yaw, pitch = head_yaw_pitch(pts.reshape(-1, 2), w, h)
        assert abs(abs(yaw) - abs(true_yaw)) < 2.0
        assert abs(pitch) < 2.0
        assert is_facing(yaw, pitch) == (abs(true_yaw) < 20)


def test_face_boxes_become_viewers():
    pytest.importorskip("cv2")
    import importlib.util, pathlib
    spec = importlib.util.spec_from_file_location("run", pathlib.Path(__file__).parents[1] / "laptop" / "run.py")
    run_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run_mod)
    # A 100 px face dead centre and a 50 px face on the right of a 640 px frame.
    viewers = run_mod.faces_to_viewers([(270, 200, 100, 100), (540, 200, 50, 50)], 640, 60.0, flip=False)
    assert viewers[0].azimuth == pytest.approx(0.0, abs=0.01)
    assert viewers[1].azimuth > 20
    assert viewers[1].distance == pytest.approx(2 * viewers[0].distance)


def test_jitter_does_not_stop_the_peek():
    import random
    from averted.smoothing import ViewerSmoother

    random.seed(0)
    raw_brain, smooth_brain = MirrorBrain(), MirrorBrain()
    sm = ViewerSmoother()
    for _ in range(int(4.0 / DT)):
        az = 15 + random.uniform(-0.25, 0.25)       # about a pixel of detector jitter
        d = 1.2 + random.uniform(-0.01, 0.01)
        raw_brain.update([Viewer(az, d)], DT)
        smooth_brain.update([sm.update(az, d)], DT)
    # A pixel of jitter must not count as moving, with or without smoothing.
    assert raw_brain.state == State.PEEK
    assert smooth_brain.state == State.PEEK


def test_slow_drift_eventually_counts_as_moving():
    brain = MirrorBrain()
    v = Viewer(15, 1.2)
    run(brain, v, 3.5)
    assert brain.state == State.PEEK
    az = 15.0
    for _ in range(int(2.0 / DT)):      # creep 2 deg/s: slow, but it adds up
        az += 2.0 * DT
        brain.update([Viewer(az, 1.2)], DT)
        if brain.state == State.FLINCH:
            break
    assert brain.state == State.FLINCH


def test_smoother_facing_hysteresis():
    from averted.smoothing import ViewerSmoother

    sm = ViewerSmoother(facing_on=15, facing_off=22)
    assert sm.update(0, 1, yaw=10).facing
    assert sm.update(0, 1, yaw=18).facing           # inside the band: stays facing
    assert not sm.update(0, 1, yaw=25).facing
    assert not sm.update(0, 1, yaw=18).facing       # inside the band: stays not facing
    assert sm.update(0, 1, yaw=12).facing


def test_smoother_does_not_blend_across_a_jump():
    from averted.smoothing import ViewerSmoother

    sm = ViewerSmoother()
    sm.update(-30, 1)
    assert sm.update(30, 1).azimuth == 30
