"""Class build: webcam on a laptop, Arduino driving two servos.

    python laptop/run.py --serial /dev/tty.usbmodem1101 --preview
    python laptop/run.py --preview                      # no Arduino, just watch it think
    python laptop/run.py --video clip.mp4 --headless    # run on a recording

Faces are found with OpenCV's built-in Haar cascade. Each face becomes a
Viewer: its bearing comes from where it sits in the frame, its distance from
how wide it is. Nothing is saved. Frames only live in memory for one loop.
"""

from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from averted.behavior import Config, MirrorBrain, Viewer  # noqa: E402
from averted.motion import MotionLimiter  # noqa: E402
from averted.protocol import encode  # noqa: E402
from averted.smoothing import ViewerSmoother  # noqa: E402

FACE_WIDTH_M = 0.15   # average adult face width, good enough to tell near from far


def faces_to_viewers(faces, frame_w: int, hfov_deg: float, flip: bool) -> list[Viewer]:
    f_px = (frame_w / 2) / math.tan(math.radians(hfov_deg) / 2)
    viewers = []
    for (x, _y, w, _h) in faces:
        cx = x + w / 2 - frame_w / 2
        az = math.degrees(math.atan2(cx, f_px))
        if flip:
            az = -az
        dist = f_px * FACE_WIDTH_M / max(w, 1)
        viewers.append(Viewer(azimuth=az, distance=dist))
    return viewers


def draw_preview(frame, faces, pan: float, tilt: float, state: str):
    for (x, y, w, h) in faces:
        cv2.rectangle(frame, (x, y), (x + w, y + h), (60, 60, 230), 2)
    h, w = frame.shape[:2]
    # A little top-down view of the mirror in the corner.
    cx, cy, r = w - 70, h - 30, 50
    a = math.radians(pan)
    nx, ny = int(cx + r * math.sin(a)), int(cy - r * math.cos(a))
    gx, gy = int(25 * math.cos(a)), int(25 * math.sin(a))
    cv2.line(frame, (cx - gx, cy - gy), (cx + gx, cy + gy), (200, 200, 200), 5)
    cv2.line(frame, (cx, cy), (nx, ny), (0, 165, 255), 1)
    cv2.putText(frame, f"{state}  pan {pan:+.0f}  tilt {tilt:+.0f}", (10, 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    return frame


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--video", help="read frames from a video file instead of a camera")
    ap.add_argument("--serial", help="Arduino serial port; leave out to run without hardware")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--hfov", type=float, default=60.0, help="camera horizontal field of view, degrees")
    ap.add_argument("--flip", action="store_true", help="use if the mirror turns toward people instead of away")
    ap.add_argument("--preview", action="store_true", help="show the camera with an overlay")
    ap.add_argument("--headless", action="store_true", help="no window, print state changes")
    ap.add_argument("--max-frames", type=int, default=0)
    args = ap.parse_args(argv)

    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    if cascade.empty():
        print("could not load the face cascade", file=sys.stderr)
        return 1

    cap = cv2.VideoCapture(args.video if args.video else args.camera)
    if not cap.isOpened():
        print("could not open the camera or video", file=sys.stderr)
        return 1

    port = None
    if args.serial:
        import serial  # pyserial

        port = serial.Serial(args.serial, args.baud, timeout=0)
        time.sleep(2.0)  # most Arduinos reset when the port opens

    brain = MirrorBrain(Config())
    smoother = ViewerSmoother()
    pan, tilt = MotionLimiter(0.0), MotionLimiter(0.0)
    last = time.monotonic()
    last_state = None
    n = 0

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            now = time.monotonic()
            dt = min(now - last, 0.2)
            last = now

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(40, 40))
            viewers = faces_to_viewers(faces, frame.shape[1], args.hfov, args.flip)
            if viewers:
                # Only the closest person matters, so only they get smoothed.
                closest = min(viewers, key=lambda v: v.distance)
                viewers = [smoother.update(closest.azimuth, closest.distance)]
            else:
                smoother.reset()

            cmd = brain.update(viewers, dt)
            p = pan.step(cmd.pan, cmd.max_speed, cmd.max_accel, dt)
            t = tilt.step(cmd.tilt, cmd.max_speed, cmd.max_accel, dt)
            if port is not None:
                port.write(encode(p, t))

            if cmd.state != last_state:
                print(f"{now:10.2f}  {cmd.state.value:7s}  faces={len(viewers)}  pan={p:+.1f}")
                last_state = cmd.state

            if args.preview and not args.headless:
                cv2.imshow("Averted", draw_preview(frame, faces, p, t, cmd.state.value))
                if cv2.waitKey(1) & 0xFF in (27, ord("q")):
                    break

            n += 1
            if args.max_frames and n >= args.max_frames:
                break
    finally:
        cap.release()
        if port is not None:
            port.write(encode(0.0, 0.0))
            port.close()
        if args.preview and not args.headless:
            cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
