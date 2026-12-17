#!/usr/bin/env python3
"""Render the documentation figures: a 3D GIF and a still PNG of every scenario.

The scenario runs without ROS, driven by the example (avoid, goto) or baseline
(sumo, soccer, ctf) controllers as in tests/headless.py, and an offscreen Genesis
camera records it. The scoreboard and the referee's message are drawn on every
frame, as in the Genesis window, and the goals of `goto` are drawn as discs.

Each shot records a fixed window of a seeded, deterministic run in which the
expected outcome happens (a goal, a point, a robot pushed off the ring); the
script fails if the referee does not announce it inside the window.

Needs Genesis and an OpenGL context (EGL or a display), e.g. inside the simulator image:

    docker run --rm -v "$PWD:/repo" -w /repo -e PYOPENGL_PLATFORM=egl hero-sim-sim:cpu \
        python tools/render_media.py --out docs/assets/media

Outputs <out>/<scenario>.gif and <out>/<scenario>.png.
"""
from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

import headless  # noqa: E402  (sets up sys.path and the ROS stubs)


class ChargeDemo:
    """Demo driver for figures only, not a sumo strategy: turn towards the opponent and drive
    at it at the speed limit. It ignores the edge of the ring and falls off whenever it misses."""

    def compute_command(self, me, opp, speed, now):
        error = math.atan2(opp[1] - me[1], opp[0] - me[0]) - me[2]
        error = math.atan2(math.sin(error), math.cos(error))
        return 0.20 * max(0.0, math.cos(error)), max(-4.0, min(4.0, 5.0 * error))


@dataclass
class Shot:
    robots: int | None
    seed: int
    skip: float  # s simulated before recording starts
    seconds: float  # s recorded at most
    scale: float  # camera distance scale
    expect: str = ""  # a referee message that must appear while recording
    choice: dict = field(default_factory=dict)  # controllers that differ from tests/headless.py DEFAULTS
    demo: dict = field(default_factory=dict)  # robot index -> demo driver class (figures only)
    elev: float = 70.0  # camera elevation (deg)
    clearance: float = 0.0  # minimum lidar range (m) every robot must keep while recording (0.037 = contact)
    post: float = 2.4  # s recorded after the expected message appears (the referee pauses 2-2.5 s)


SHOTS = {
    # one robot: it starts facing the cylinder, turns away from it, then follows the walls
    "avoid": Shot(1, 1, 0.5, 16.0, 1.15, clearance=0.10),
    "goto": Shot(2, 1, 0.5, 12.0, 1.15),
    # the baseline (hero_1) against the demo driver, which pushes it off the ring after ~9 s
    "sumo": Shot(2, 1, 0.0, 20.0, 1.05, expect="hero_0 wins", demo={0: ChargeDemo}, elev=45.0),
    # the blue baseline against an untouched red template (standing still): goal after ~11 s
    "soccer": Shot(6, 1, 0.0, 20.0, 0.95, expect="Goal for blue", choice={"red": "soccer_template"}),
    "ctf": Shot(4, 1, 52.0, 20.0, 1.15, expect="Point for"),
}


def camera_for(sc, scale: float, res, elev_deg: float = 70.0) -> dict:
    a = sc.arena
    size = 2 * a["r"] if a["shape"] == "circle" else max(a["w"], a["h"])
    d = 1.35 * size * scale
    elev = math.radians(elev_deg)
    return {"res": res, "pos": (0.0, -d * math.cos(elev), d * math.sin(elev)), "lookat": (0.0, 0.0, 0.0),
            "fov": 40}


class Projector:
    """World point -> pixel for the pinhole camera of camera_for (vertical fov, z up)."""

    def __init__(self, cam: dict):
        import numpy as np

        self.np = np
        self.pos = np.array(cam["pos"], dtype=float)
        f = np.array(cam["lookat"], dtype=float) - self.pos
        self.f = f / np.linalg.norm(f)
        r = np.cross(self.f, (0.0, 0.0, 1.0))
        self.r = r / np.linalg.norm(r)
        self.u = np.cross(self.r, self.f)
        self.w, self.h = cam["res"]
        self.focal = (self.h / 2) / math.tan(math.radians(cam["fov"]) / 2)

    def __call__(self, x, y, z=0.0):
        v = self.np.array((x, y, z)) - self.pos
        zc = v @ self.f
        return (self.w / 2 + self.focal * (v @ self.r) / zc, self.h / 2 - self.focal * (v @ self.u) / zc)


def fonts():
    from PIL import ImageFont

    try:
        import genesis.ext.pyrender as pr

        bold = Path(pr.__file__).parent / "fonts" / "OpenSans-Bold.ttf"
        return ImageFont.truetype(str(bold), 20), ImageFont.truetype(str(bold), 34)
    except Exception:  # pragma: no cover - any Pillow font will do
        return ImageFont.load_default(20), ImageFont.load_default(34)


def overlay(img, board: str, message: str, markers, project, font, big):
    """Scoreboard band at the top, referee message at the bottom, goal discs (goto) on the floor."""
    from PIL import Image, ImageDraw

    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for m in markers:
        if m.get("kind") != "target":
            continue
        ring = [project(m["x"] + m["r"] * math.cos(a), m["y"] + m["r"] * math.sin(a), 0.002)
                for a in [k * 2 * math.pi / 32 for k in range(32)]]
        rgb = tuple(int(255 * c) for c in m["color"])
        d.polygon(ring, fill=(*rgb, 120), outline=(*rgb, 255), width=3)
        cx, cy = project(m["x"], m["y"], 0.002)
        d.line([(cx - 5, cy), (cx + 5, cy)], fill=(255, 255, 255, 230), width=2)
        d.line([(cx, cy - 5), (cx, cy + 5)], fill=(255, 255, 255, 230), width=2)
    if board:
        w = d.textlength(board, font=font)
        d.rounded_rectangle([(img.width - w) / 2 - 12, 6, (img.width + w) / 2 + 12, 38], 8, fill=(20, 22, 28, 200))
        d.text((img.width / 2, 22), board, font=font, fill=(255, 255, 255, 255), anchor="mm")
    if message:  # low in the frame, so that it does not hide the play
        y = img.height - 34
        w = d.textlength(message, font=big)
        d.rounded_rectangle([(img.width - w) / 2 - 16, y - 24, (img.width + w) / 2 + 16, y + 24], 10,
                            fill=(255, 255, 255, 215))
        d.text((img.width / 2, y), message, font=big, fill=(150, 10, 33, 255), anchor="mm")
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


def render(name: str, out: Path, res, fps: int) -> None:
    import numpy as np
    from PIL import Image

    from psr_sim.scenarios import SCENARIOS
    from psr_sim.world import World

    shot = SHOTS[name]
    sc = SCENARIOS[name](shot.robots, shot.seed)
    cam = camera_for(sc, shot.scale, res, shot.elev)
    world = World(sc, camera=cam)
    nodes = headless.make_nodes(sc, shot.choice)
    for i, driver in shot.demo.items():
        nodes[i] = driver()
    project, (font, big) = Projector(cam), fonts()
    every = max(1, round(1.0 / (fps * 0.02)))  # control ticks (50 Hz) between frames
    frames, seen, tick, event_frame, end = [], set(), 0, None, shot.skip + shot.seconds
    closest = math.inf
    while world.t < end:
        st = world.tick()
        headless.drive(world, nodes, st)
        tick += 1
        if world.t >= shot.skip:
            closest = min(closest, *(min(r["ranges"]) for r in st["robots"]))
        if world.t >= shot.skip and tick % every == 0:
            if st["message"]:
                seen.add(st["message"])
                if event_frame is None and shot.expect and shot.expect in st["message"]:
                    event_frame = len(frames)
                    end = min(end, world.t + shot.post)
            rgb = Image.fromarray(np.asarray(world.camera.render()[0], dtype=np.uint8))
            frames.append(overlay(rgb, sc.scoreboard(), st["message"], sc.markers(), project, font, big))
    world.close()
    if closest < shot.clearance:
        sys.exit(f"{name}: a robot came within {closest:.3f} m of something while recording")
    if shot.expect and event_frame is None:
        sys.exit(f"{name}: expected a message with {shot.expect!r} while recording, saw {sorted(seen)}")
    still = frames[event_frame if event_frame is not None else len(frames) // 2]
    still.save(out / f"{name}.png", optimize=True)
    palette = still.quantize(colors=128, method=Image.Quantize.MEDIANCUT)
    gif = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    gif[0].save(out / f"{name}.gif", save_all=True, append_images=gif[1:], duration=int(1000 / fps), loop=0,
                optimize=True, disposal=1)
    print(f"{name}: {len(frames)} frames -> {out / (name + '.gif')}; messages {sorted(seen)}; "
          f"closest lidar range {closest:.3f} m; final {sc.scoreboard()!r}", flush=True)


def main() -> None:
    import subprocess

    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("scenarios", nargs="*", help=f"any of {', '.join(SHOTS)} (default: all)")
    p.add_argument("--out", type=Path, default=ROOT / "docs" / "assets" / "media")
    p.add_argument("--width", type=int, default=720)
    p.add_argument("--height", type=int, default=450)
    p.add_argument("--fps", type=int, default=12)
    args = p.parse_args()
    names = args.scenarios or list(SHOTS)
    unknown = set(names) - set(SHOTS)
    if unknown:
        p.error(f"unknown scenario(s): {', '.join(sorted(unknown))}")
    args.out.mkdir(parents=True, exist_ok=True)
    if len(names) == 1:
        render(names[0], args.out, (args.width, args.height), args.fps)
        return
    for name in names:  # Genesis initialises once per process: one process per scenario
        subprocess.run([sys.executable, __file__, name, "--out", str(args.out), "--width", str(args.width),
                        "--height", str(args.height), "--fps", str(args.fps)], check=True)


if __name__ == "__main__":
    main()
