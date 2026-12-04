# Averted

A mirror that won't look at you.

Face tracking is usually built to find your face and hand it back to you.
Averted uses the same tools to keep it from you.

**[Try it in your browser](https://otto1221.github.io/averted/)** · it uses your webcam, and nothing leaves your computer

<!-- Critique video (Dec 7, 2026) goes here: a person walking up and the mirror turning away. -->

A small round mirror stands on a motorized mount at face height, with a camera
beside it. Walk toward it and it turns away, faster the closer you get. Stand
still long enough and it comes back, slowly, then pulls away again the moment
you move. When the room is empty it goes back to facing no one.

The camera looks at you very closely and saves nothing. A sign next to the
mirror says it's watching. I count the sign as part of the work: a surveillance
camera that refuses to do its job, and you still have to decide whether to
trust it.

## Next: two mirrors

The next version follows which way your head is turned. Face it and it leaves.
Look away and it creeps back, so you only catch yourself out of the corner of
your eye. Two mirrors stand side by side, and each one turns toward the other
visitor. The only place to find your own face is in the mirror in front of a
stranger.

![Two mirrors, each pointed at the other visitor](docs/media/stranger.gif)

It is planned for a two-week public showing on campus in April 2027. Getting
there means a second mirror and mount, quieter and faster servos, a freestanding
plinth, and moving the tracking onto an NVIDIA Jetson Orin NX I already own, so
it runs on its own without a laptop.

## Built so far

The first version is one mirror, two servos, an Arduino, and face detection on
a laptop. It is my final project for ART 2701 at Cornell, made for the critique on
December 7, 2026. The browser sketch above runs the same behavior code.

---

## How it's built

### How it decides

All of the behavior lives in [`averted/behavior.py`](averted/behavior.py).
Everything else just tells it where people are and carries out the angle it
asks for.

- **idle**: nobody there, drift back to face the room
- **avert**: turn away from the closest person, harder and faster the closer they are
- **peek**: they've held still for 3 seconds, so creep back toward them
- **flinch**: they moved while it was peeking, so snap away
- **return**: (head-direction mode) they looked away, so drift back

"Still" means staying inside a small zone around where you stopped, so a
detector's pixel of jitter doesn't count as moving.
[`averted/smoothing.py`](averted/smoothing.py) steadies the camera's reading,
with a gap between "looking at it" and "looking away" so the mirror doesn't
flicker when your head is right on the edge.

It also avoids swinging past your face to get to the other side unless the
mount runs out of travel, and when it has to, it does it fast.
[`averted/motion.py`](averted/motion.py) shapes every move with speed and
acceleration limits, which is the difference between looking nervous and
looking like a machine.

![The mirror, simulated from above, turning away from a visitor](docs/media/sim.gif)

![Mirror angle over time](docs/media/pan_trace.png)

### Status

| Part | Status |
|---|---|
| Behavior (avert, peek, flinch, return) | Written and unit tested, in Python and in the browser port |
| Simulation | Runs anywhere: `python sim/simulate.py` |
| Class build: laptop, Arduino, 2 servos | Built for the ART 2701 critique, Dec 7, 2026 |
| Browser sketch | Live at the link above |
| Head direction (`averted/headpose.py`) | Math tested on synthetic faces |
| Two mirrors (`averted/stranger.py`) | Simulated |
| Jetson Orin NX, standalone | Next, see [`jetson/`](jetson/README.md) |

Frames are processed in memory and dropped. Nothing is recorded, stored, or sent anywhere.

### Running it

```bash
pip install -r requirements.txt
pytest                                   # behavior tests
python sim/simulate.py                   # regenerate the GIFs in docs/media
python laptop/run.py --preview           # webcam only, no hardware
python laptop/run.py --serial /dev/tty.usbmodem1101 --preview   # with the Arduino
```

Arduino: upload [`firmware/averted/averted.ino`](firmware/averted/averted.ino)
(pan servo on pin 9, tilt on pin 10). It reads lines like `<-42.5,-8.0>` and
drifts home if the computer goes quiet.

Browser sketch: open `docs/index.html` through any local server
(`python -m http.server -d docs`), or use the GitHub Pages link above.

### Layout

```
averted/    behavior, motion shaping, smoothing, serial protocol, head pose, two-mirror mode
laptop/     class build: webcam -> behavior -> Arduino
firmware/   Arduino sketch
docs/       browser sketch (GitHub Pages) and media
sim/        top-down simulation
jetson/     plan for the standalone version
tests/      pytest + node tests
```
