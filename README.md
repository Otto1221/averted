# Averted

A mirror that won't look at you.

**[Try it in your browser →](https://otto1221.github.io/averted/)** (uses your webcam; nothing leaves your computer)

![The mirror, simulated from above, turning away from a visitor](docs/media/sim.gif)

A small round mirror sits on a motorized mount at face height, with a camera
beside it. Walk toward it and it turns away, faster the closer you get. Stand
still long enough and it slowly comes back, then pulls away again the moment
you move. When the room is empty it goes back to facing no one.

The next version follows which way your head is turned. Face it and it
leaves. Look off to the side and it creeps back, so you only catch yourself
out of the corner of your eye. Two mirrors stand side by side, and each one
turns toward the other visitor: the only place to find your own face is in
the mirror in front of a stranger.

Face tracking is usually built to find your face and hand it back to you.
This uses the same tools to keep it from you.

Averted started as my final project for ART 2701 at Cornell, fall 2026.

## Status

| Part | Status |
|---|---|
| Behavior (avert, peek, flinch, return) | Written and unit tested, in Python and in the browser port |
| Simulation (the GIFs here) | Runs anywhere: `python sim/simulate.py` |
| Browser sketch | Mouse mode tested headless. Camera mode needs a real webcam to test. |
| Class build: laptop + Arduino + 2 servos | Built for the ART 2701 critique on Dec 7, 2026. Video to come. |
| Head direction (`averted/headpose.py`) | Math tested on synthetic faces, not yet on people |
| Jetson Orin NX, standalone | Planned, see [`jetson/`](jetson/README.md) |
| Two mirrors (`averted/stranger.py`) | Simulated only |

![Two mirrors, each pointed at the other visitor](docs/media/stranger.gif)

## How it decides

All of the behavior lives in [`averted/behavior.py`](averted/behavior.py).
Everything else just tells it where people are and carries out the angle it
asks for.

- **idle**: nobody there, drift back to face the room
- **avert**: turn away from the closest person, harder and faster the closer they are
- **peek**: they've held still for 3 seconds, so creep back toward them
- **flinch**: they moved while it was peeking, so snap away
- **return**: (head-direction mode) they looked away, so drift back

It also avoids swinging past your face to get to the other side unless the
mount runs out of travel, and when it has to, it does it fast.
[`averted/motion.py`](averted/motion.py) shapes every move with speed and
acceleration limits, which is the difference between looking nervous and
looking like a machine.

![Mirror angle over time](docs/media/pan_trace.png)

## Privacy

The camera looks at you closely and saves nothing. Frames are processed in
memory and dropped. Nothing is recorded, stored, or sent anywhere. The public
version will have a sign next to it saying the mirror is watching.

## Running it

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

## Layout

```
averted/    behavior, motion shaping, serial protocol, head pose, two-mirror mode
laptop/     class build: webcam -> behavior -> Arduino
firmware/   Arduino sketch
docs/       browser sketch (GitHub Pages) and media
sim/        top-down simulation
jetson/     plan for the standalone version
tests/      pytest + node tests
```

## Credits

Concept, build and critique: Donglin Liu. Parts of the code were written with
Claude (Anthropic) as a pair programmer; those commits say so.
