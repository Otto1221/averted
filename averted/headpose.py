"""Which way is someone's head pointed?

Used by the grant version so the mirror can react to where you're facing,
not just where you're standing. Six facial landmarks are matched to a generic
3D face with OpenCV's solvePnP. The landmarks can come from any detector
(MediaPipe Face Mesh on the Jetson, for example).

Note: this is head direction, not eye direction. That's on purpose. If you
turn your head away, the mirror comes back, and you catch yourself with your
eyes.
"""

from __future__ import annotations

import math

import numpy as np

# Generic face model in millimetres (nose tip at the origin, +y up, +z toward the camera).
FACE_MODEL = np.array([
    (0.0, 0.0, 0.0),          # nose tip
    (0.0, -63.6, -12.5),      # chin
    (-43.3, 32.7, -26.0),     # left eye outer corner
    (43.3, 32.7, -26.0),      # right eye outer corner
    (-28.9, -28.9, -24.1),    # left mouth corner
    (28.9, -28.9, -24.1),     # right mouth corner
], dtype=np.float64)

# Matching MediaPipe Face Mesh landmark indices, in the same order as FACE_MODEL.
MEDIAPIPE_IDS = (1, 152, 33, 263, 61, 291)


def camera_matrix(width: int, height: int, hfov_deg: float = 60.0) -> np.ndarray:
    f = (width / 2) / math.tan(math.radians(hfov_deg) / 2)
    return np.array([[f, 0, width / 2], [0, f, height / 2], [0, 0, 1]], dtype=np.float64)


def head_yaw_pitch(points_2d: np.ndarray, width: int, height: int, hfov_deg: float = 60.0) -> tuple[float, float]:
    """Return (yaw, pitch) in degrees. Yaw 0 means looking straight at the camera."""
    import cv2

    K = camera_matrix(width, height, hfov_deg)
    ok, rvec, _ = cv2.solvePnP(FACE_MODEL, np.asarray(points_2d, dtype=np.float64), K, None,
                               flags=cv2.SOLVEPNP_ITERATIVE)
    if not ok:
        raise ValueError("solvePnP failed")
    R, _ = cv2.Rodrigues(rvec)
    # The model's +z points toward the camera, so the head's forward axis is R @ (0, 0, 1).
    fwd = R @ np.array([0.0, 0.0, 1.0])
    # Camera looks down +z, so a face looking at it has forward ~ (0, 0, -1).
    yaw = math.degrees(math.atan2(fwd[0], -fwd[2]))
    pitch = math.degrees(math.atan2(-fwd[1], -fwd[2]))
    return yaw, pitch


def is_facing(yaw: float, pitch: float, yaw_limit: float = 20.0, pitch_limit: float = 25.0) -> bool:
    """Is the head pointed roughly at the camera (which sits right next to the mirror)?"""
    return abs(yaw) < yaw_limit and abs(pitch) < pitch_limit
