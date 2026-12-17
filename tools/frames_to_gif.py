#!/usr/bin/env python3
"""Join PNG frames (e.g. from tools/capture_web.mjs) into a looping GIF.

    python tools/frames_to_gif.py "out/web-*.png" docs/assets/media/web.gif --fps 10 --width 720
"""
from __future__ import annotations

import argparse
import glob

from PIL import Image


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("pattern", help="glob of the frames, sorted by name")
    p.add_argument("gif")
    p.add_argument("--fps", type=int, default=10)
    p.add_argument("--width", type=int, default=0, help="resize to this width (0: keep)")
    args = p.parse_args()
    frames = []
    for path in sorted(glob.glob(args.pattern)):
        im = Image.open(path).convert("RGB")
        if args.width:
            im = im.resize((args.width, round(im.height * args.width / im.width)), Image.LANCZOS)
        frames.append(im)
    if not frames:
        raise SystemExit(f"no frames match {args.pattern}")
    palette = frames[len(frames) // 2].quantize(colors=128, method=Image.Quantize.MEDIANCUT)
    gif = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    gif[0].save(args.gif, save_all=True, append_images=gif[1:], duration=int(1000 / args.fps), loop=0, optimize=True)
    print(f"{len(frames)} frames -> {args.gif}")


if __name__ == "__main__":
    main()
