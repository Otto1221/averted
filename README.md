# Averted

*2026. Acrylic mirror, servo motors, camera, microcontroller, custom software. Dimensions variable.*

A mirror that won't look at you.

**[Try it in your browser →](https://otto1221.github.io/averted/)**
It uses your webcam. Nothing leaves your computer.

<!-- Critique video (Dec 7, 2026) goes here: a person walking up and the mirror turning away. -->

A small round mirror stands on a mount at face height, with a camera beside it.
Walk toward it and it turns away, faster the closer you get. Stand still long
enough and it comes back to you, slowly, then pulls away again the moment you
move. When the room is empty it goes back to facing no one.

Face tracking is usually built to find your face and hand it back to you: to
unlock your phone or put a filter on you. Averted uses the same
tools to keep your face from you. The camera studies you closely and saves
nothing. A sign next to the mirror says it's watching, and I count the sign as
part of the work. You still have to decide whether to believe it.

I keep going back and forth on whether the piece is shy or rude.

## How it behaves

It has a small temperament, and most of the work went into tuning it.

- **Idle.** Nobody's there. It drifts back and faces the room.
- **Avert.** Someone arrives. It turns away from whoever is closest, harder the closer they come.
- **Peek.** They've held still for three seconds. It creeps back toward them.
- **Flinch.** They move while it's peeking, and it snaps away.
- **Return.** In the head-direction version, they look somewhere else, and it drifts back to them.

It won't swing across your face to get to the other side unless it runs out of
room, and when it has to, it does it fast. Every move eases in and out. That
timing is most of the difference between something that looks nervous and
something that looks like a machine.

![The mirror seen from above, turning away from a visitor](docs/media/sim.gif)

## Next: two mirrors

The next version follows which way your head is turned. Face it and it leaves.
Look away and it creeps back, so you only catch yourself out of the corner of
your eye.

Two mirrors stand side by side, and each one turns toward the other visitor.
The only place to find your own face is in the mirror in front of a stranger.

![Two mirrors seen from above, each pointed at the other visitor](docs/media/stranger.gif)

It's planned for a two-week public showing on campus in April 2027. Getting
there takes a second mirror and mount, quieter and faster servos, a
freestanding plinth, and moving the tracking onto an NVIDIA Jetson Orin NX
inside the plinth so it runs without a laptop.

## So far

The first version is one mirror, two servos, an Arduino, and face detection on
a laptop. It's my final project for ART 2701 at Cornell, made for the critique
on December 7, 2026. The browser sketch runs the same behavior code as the
installation.

---

## For builders

All of the behavior lives in [`averted/behavior.py`](averted/behavior.py).
Everything else tells it where people are and carries out the angle it asks
for. [`averted/motion.py`](averted/motion.py) shapes every move with speed and
acceleration limits. [`averted/smoothing.py`](averted/smoothing.py) steadies
the camera's reading, so a pixel of detector jitter doesn't count as moving and
the mirror doesn't flicker when your head is right on the edge of facing it.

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
