#!/usr/bin/env python3
"""Render the documentation figures: a 3D GIF and a still PNG of every scenario.

The scenario runs without ROS, driven by the example (avoid, goto) or baseline
(sumo, soccer, ctf) controllers as in tests/headless.py, and an offscreen Genesis
camera records it. Needs Genesis and an OpenGL context (EGL or a display), e.g.
inside the simulator image:

    docker run --rm -v "$PWD:/repo" -w /repo -e PYOPENGL_PLATFORM=egl hero-sim-sim:cpu \
        python tools/render_media.py --out docs/assets/media

Outputs <out>/<scenario>.gif and <out>/<scenario>.png.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

import headless  # noqa: E402  (sets up sys.path and the ROS stubs)

# scenario: (robots, seconds skipped before recording, seconds recorded, camera distance scale,
#            controllers that differ from tests/headless.py DEFAULTS)
SHOTS = {
    "avoid": (2, 1.0, 10.0, 1.15, {}),
    "goto": (2, 0.5, 10.0, 1.15, {}),
    "sumo": (2, 0.5, 16.0, 1.5, {"sumo0": "sumo_template"}),  # an untouched template against the baseline
    "soccer": (6, 0.5, 12.0, 0.95, {}),
    "ctf": (4, 52.0, 16.0, 1.15, {}),  # a window in which the baseline attacker scores (seed 1)
}


def camera_for(sc, scale: float, res) -> dict:
    a = sc.arena
    size = 2 * a["r"] if a["shape"] == "circle" else max(a["w"], a["h"])
    d = 1.35 * size * scale
    elev = math.radians(70)
    return {"res": res, "pos": (0.0, -d * math.cos(elev), d * math.sin(elev)), "lookat": (0.0, 0.0, 0.0),
            "fov": 40}


def render(name: str, out: Path, res, fps: int, seed: int) -> None:
    import numpy as np
    from PIL import Image

    from psr_sim.scenarios import SCENARIOS
    from psr_sim.world import World

    robots, skip, seconds, scale, choice = SHOTS[name]
    sc = SCENARIOS[name](robots, seed)
    world = World(sc, camera=camera_for(sc, scale, res))
    nodes = headless.make_nodes(sc, choice)
    every = max(1, round(1.0 / (fps * 0.02)))  # control ticks (50 Hz) between frames
    frames, tick = [], 0
    while world.t < skip + seconds:
        st = world.tick()
        headless.drive(world, nodes, st)
        tick += 1
        if world.t >= skip and tick % every == 0:
            rgb = world.camera.render()[0]
            frames.append(Image.fromarray(np.asarray(rgb, dtype=np.uint8)))
    world.close()
    still = frames[len(frames) // 2]
    still.save(out / f"{name}.png", optimize=True)
    palette = still.quantize(colors=128, method=Image.Quantize.MEDIANCUT)
    gif = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    gif[0].save(out / f"{name}.gif", save_all=True, append_images=gif[1:], duration=int(1000 / fps), loop=0,
                optimize=True, disposal=1)
    print(f"{name}: {len(frames)} frames -> {out / (name + '.gif')} (final score {st['game']})", flush=True)


def main() -> None:
    import subprocess

    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("scenarios", nargs="*", help=f"any of {', '.join(SHOTS)} (default: all)")
    p.add_argument("--out", type=Path, default=ROOT / "docs" / "assets" / "media")
    p.add_argument("--width", type=int, default=720)
    p.add_argument("--height", type=int, default=450)
    p.add_argument("--fps", type=int, default=12)
    p.add_argument("--seed", type=int, default=1)
    args = p.parse_args()
    names = args.scenarios or list(SHOTS)
    unknown = set(names) - set(SHOTS)
    if unknown:
        p.error(f"unknown scenario(s): {', '.join(sorted(unknown))}")
    args.out.mkdir(parents=True, exist_ok=True)
    if len(names) == 1:
        render(names[0], args.out, (args.width, args.height), args.fps, args.seed)
        return
    for name in names:  # Genesis initialises once per process: one process per scenario
        subprocess.run([sys.executable, __file__, name, "--out", str(args.out), "--width", str(args.width),
                        "--height", str(args.height), "--fps", str(args.fps), "--seed", str(args.seed)], check=True)

if __name__ == "__main__":
    main()
