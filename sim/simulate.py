"""Run the behaviour on scripted visitors and draw it from above.

No camera or servos needed. Writes:
  docs/media/sim.gif         one mirror, one visitor (approach, wait, peek, flinch, leave)
  docs/media/stranger.gif    two mirrors, two visitors
  docs/media/pan_trace.png   mirror angle over time for the first scenario

    python sim/simulate.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from averted.behavior import MirrorBrain, State, Viewer, bearing  # noqa: E402
from averted.motion import MotionLimiter  # noqa: E402
from averted.stranger import Person, StrangerPair  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "docs" / "media"
FPS = 15
DT = 1 / FPS

COLORS = {
    State.IDLE: "#9a9a9a",
    State.AVERT: "#c0392b",
    State.PEEK: "#2e86c1",
    State.FLINCH: "#e67e22",
    State.RETURN: "#27ae60",
    State.STRANGER: "#8e44ad",
}


def lerp(a, b, t):
    return a + (b - a) * t


def solo_path(t: float):
    """Where the visitor is at time t. None means nobody is there."""
    if t < 1.5:
        return None
    if t < 6.0:            # walk in from the left and come close
        u = (t - 1.5) / 4.5
        return lerp(-1.6, 0.25, u), lerp(2.8, 0.9, u)
    if t < 13.5:           # stand still (it starts to peek)
        return 0.25, 0.9
    if t < 14.1:           # small step to the right (it flinches)
        u = (t - 13.5) / 0.6
        return lerp(0.25, 0.55, u), 0.9
    if t < 16.5:           # stand still again
        return 0.55, 0.9
    if t < 19.5:           # walk off to the right
        u = (t - 16.5) / 3.0
        return lerp(0.55, 2.4, u), lerp(0.9, 2.2, u)
    return None


def mirror_segment(x0, pan_deg, half=0.25):
    # Mirror normal points along the pan direction; the glass is perpendicular to it.
    a = math.radians(pan_deg)
    tx, tz = math.cos(a), -math.sin(a)
    return [x0 - half * tx, x0 + half * tx], [-half * tz, half * tz]


def normal_ray(x0, pan_deg, length=0.6):
    a = math.radians(pan_deg)
    return [x0, x0 + length * math.sin(a)], [0, length * math.cos(a)]


def setup_axes(ax, title):
    ax.set_xlim(-2.2, 2.2)
    ax.set_ylim(-0.4, 3.1)
    ax.set_aspect("equal")
    ax.axhline(-0.05, color="#444", lw=3)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title(title, fontsize=10)
    for s in ax.spines.values():
        s.set_visible(False)


def run_solo():
    brain = MirrorBrain()
    pan = MotionLimiter(0.0)
    frames = []
    t = 0.0
    while t < 23.0:
        pos = solo_path(t)
        viewers = [] if pos is None else [Viewer(bearing(0, *pos), math.hypot(*pos))]
        cmd = brain.update(viewers, DT)
        pan.step(cmd.pan, cmd.max_speed, cmd.max_accel, DT)
        frames.append((t, pos, pan.position, brain.state))
        t += DT
    return frames


def draw_solo(frames):
    fig, ax = plt.subplots(figsize=(4.8, 3.9), dpi=80)

    def update(i):
        ax.clear()
        t, pos, pan, state = frames[i]
        setup_axes(ax, "Averted (simulated, seen from above)")
        xs, zs = mirror_segment(0, pan)
        ax.plot(xs, zs, color="#5d6d7e", lw=5, solid_capstyle="round")
        rx, rz = normal_ray(0, pan)
        ax.plot(rx, rz, color=COLORS[state], lw=1.5, ls="--")
        if pos is not None:
            ax.plot(*pos, "o", ms=11, color="#222")
        ax.text(-2.1, 2.85, f"{state.value}", color=COLORS[state], fontsize=12, weight="bold")
        ax.text(2.1, 2.85, f"t = {t:4.1f}s", ha="right", fontsize=9, color="#666")
        ax.text(0, -0.32, "dashed line: where the mirror is pointing", ha="center", fontsize=7, color="#888")

    anim = FuncAnimation(fig, update, frames=len(frames))
    anim.save(OUT / "sim.gif", writer=PillowWriter(fps=FPS))
    plt.close(fig)


def plot_trace(frames):
    fig, ax = plt.subplots(figsize=(7, 2.8), dpi=110)
    ts = [f[0] for f in frames]
    ax.plot(ts, [f[2] for f in frames], color="#5d6d7e", lw=2, label="mirror angle")
    ax.plot(ts, [bearing(0, *f[1]) if f[1] else float("nan") for f in frames],
            color="#222", lw=1, ls=":", label="where the visitor is")
    prev = None
    for t, _, _, state in frames:
        if state != prev:
            ax.axvline(t, color=COLORS[state], lw=0.8, alpha=0.6)
            ax.text(t + 0.1, 62, state.value, color=COLORS[state], fontsize=7, rotation=90, va="top")
            prev = state
    ax.set_xlabel("time (s)")
    ax.set_ylabel("degrees")
    ax.set_ylim(-75, 75)
    ax.legend(loc="lower right", fontsize=7)
    ax.set_title("The mirror never points where the visitor is, except when it peeks", fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "pan_trace.png")
    plt.close(fig)


def run_stranger():
    mirrors = (-0.6, 0.6)
    pair = StrangerPair(mirrors)
    limiters = [MotionLimiter(0.0), MotionLimiter(0.0)]
    frames = []
    t = 0.0
    while t < 14.0:
        people = []
        if t > 1.0:   # A walks up to the left mirror
            u = min(1.0, (t - 1.0) / 3.0)
            people.append(Person(lerp(-1.9, -0.6, u), lerp(2.6, 1.0, u)))
        if t > 5.0 and t < 12.5:   # B arrives at the right mirror, later leaves
            u = min(1.0, (t - 5.0) / 3.0)
            people.append(Person(lerp(1.9, 0.6, u), lerp(2.6, 1.0, u)))
        cmds = pair.update(people, DT)
        for lim, c in zip(limiters, cmds):
            lim.step(c.pan, c.max_speed, c.max_accel, DT)
        frames.append((t, [(p.x, p.z) for p in people], [l.position for l in limiters], [c.state for c in cmds]))
        t += DT
    return mirrors, frames


def draw_stranger(mirrors, frames):
    fig, ax = plt.subplots(figsize=(4.8, 3.9), dpi=80)

    def update(i):
        ax.clear()
        t, people, pans, states = frames[i]
        setup_axes(ax, "Two mirrors: you can only see yourself in the other one")
        for mx, pan, st in zip(mirrors, pans, states):
            xs, zs = mirror_segment(mx, pan, half=0.2)
            ax.plot(xs, zs, color="#5d6d7e", lw=5, solid_capstyle="round")
            rx, rz = normal_ray(mx, pan, 0.9)
            ax.plot(rx, rz, color=COLORS[st], lw=1.5, ls="--")
        for (x, z), label in zip(people, "AB"):
            ax.plot(x, z, "o", ms=11, color="#222")
            ax.text(x, z + 0.18, label, ha="center", fontsize=9)
        label = states[0].value if len(set(states)) == 1 else "/".join(s.value for s in states)
        ax.text(-2.1, 2.85, label, fontsize=11, weight="bold", color=COLORS[states[0]])
        ax.text(2.1, 2.85, f"t = {t:4.1f}s", ha="right", fontsize=9, color="#666")

    anim = FuncAnimation(fig, update, frames=len(frames))
    anim.save(OUT / "stranger.gif", writer=PillowWriter(fps=FPS))
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    frames = run_solo()
    draw_solo(frames)
    plot_trace(frames)
    mirrors, sframes = run_stranger()
    draw_stranger(mirrors, sframes)
    print("wrote", *(p.name for p in sorted(OUT.glob("*"))))


if __name__ == "__main__":
    main()
