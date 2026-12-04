# Jetson version (planned, not built yet)

This is the grant version. Nothing in this folder has run on hardware yet.

Plan:

1. Run MediaPipe Face Mesh on the NVIDIA Jetson Orin NX inside the plinth, so
   the piece no longer needs a laptop.
2. Feed six landmarks per face into `averted/headpose.py` to get head yaw and
   pitch. `is_facing()` decides whether someone is looking at the mirror.
3. Turn on `Config(use_gaze=True)` in `averted/behavior.py`. The mirror then
   avoids you while you face it and comes back when you look away.
4. Two mirrors side by side with `averted/stranger.py`, each turning toward
   the other visitor.
5. Same serial protocol to the microcontroller as the class build.

Results (latency from camera frame to servo command, frame rate) will go here
once they are measured on the Orin, not before.
