"""Entry point: python -m hero_league league.json [--final] [--port P] (use ./run.sh league)."""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import sys
import time

from . import config
from .league import League
from .match import remove_leftovers
from .web import serve


def main() -> int:
    p = argparse.ArgumentParser(prog="./run.sh league", description="hero_sim league server.")
    p.add_argument("config", help="league JSON file (start from league/league.example.json)")
    p.add_argument("--final", action="store_true", help="one round robin with each team's final tag")
    p.add_argument("--port", type=int, default=None, help="web page port (default: the config's, 8800)")
    p.add_argument("--host", default=None, help="address of the web page (default 127.0.0.1)")
    args = p.parse_args()
    for tool in ("git", "docker"):
        if not shutil.which(tool):
            print(f"error: {tool} not found", file=sys.stderr)
            return 1
    try:
        cfg = config.load(args.config)
    except (ValueError, KeyError, OSError) as e:
        print(f"error in {args.config}: {e}", file=sys.stderr)
        return 1
    league = League(cfg, final=args.final)
    host = args.host or cfg.host
    port = args.port or cfg.port
    serve(league, host, port)
    mode = f"final (tag '{cfg.final_tag}')" if args.final else f"league (branch '{cfg.branch}', every {cfg.poll_seconds} s)"
    print(f"[league] {cfg.title}: {len(cfg.teams)} teams, {mode}", flush=True)
    print(f"[league] web page: http://{'localhost' if host in ('127.0.0.1', '0.0.0.0') else host}:{port}", flush=True)
    print(f"[league] results in {league.dir}", flush=True)

    def stop(*_):
        # Ctrl-C or SIGTERM (systemctl stop): remove the containers of the match being played, which is
        # not counted, and leave at once instead of waiting for the match to end
        print("\n[league] stopping (the match being played is not counted)", flush=True)
        remove_leftovers()
        os._exit(0)

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    league.run()
    while True:
        time.sleep(3600)


if __name__ == "__main__":
    sys.exit(main())
