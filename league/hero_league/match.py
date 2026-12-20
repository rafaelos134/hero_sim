"""Play one match headless in Docker and return the referee's score.

Two containers per match, on a Docker network without internet access:

- the simulator (hero-sim-sim:cpu, no window), whose web view the league proxies as the
  live view;
- ROS (hero-sim-ros): roscore, the bridge and the nodes of both teams, each started from
  the team's snapshot (mounted read-only) through run_file.py, with its output in its own
  log file.

The score is read from the simulator's /state. The match clock starts with a reset of the
scoreboard once both teams' nodes are up, so a slow start costs nothing.
"""

from __future__ import annotations

import json
import shlex
import subprocess
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from . import games
from .repos import ROOT

SIM_IMAGE = "hero-sim-sim:cpu"
ROS_IMAGE = "hero-sim-ros:latest"
LABEL = "hero-league=1"
STARTUP_S = 180  # simulator start (the first one compiles the Genesis kernels)
WARMUP_S = 3.0  # wall seconds between starting the nodes and the kick-off


class SystemFailure(RuntimeError):
    """The match could not be played (not the teams' fault): it is not scored."""


@dataclass
class Spec:
    id: str
    game: str
    blue: str  # team slugs
    red: str
    blue_dir: Path  # snapshots
    red_dir: Path
    seed: int
    duration: float
    first_to: int | None = None  # sumo: stop when a robot wins this many rounds
    noise: bool = True


def docker(*args: str, timeout: float = 60, check: bool = True) -> str:
    out = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)
    if check and out.returncode != 0:
        raise SystemFailure(f"docker {args[0]}: {(out.stderr or out.stdout).strip()[-300:]}")
    return out.stdout


def http_json(port: int, path: str, data: bytes | None = None) -> dict | None:
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data)
        with urllib.request.urlopen(req, timeout=2) as r:
            body = r.read()
        return json.loads(body) if body[:1] == b"{" else {}
    except (OSError, ValueError):
        return None


def ros_script(spec: Spec) -> str:
    """Bash run inside the ROS container: roscore, bridge, then every node of both teams."""
    lines = [
        "roscore >/logs/roscore.log 2>&1 &",
        "until rostopic list >/dev/null 2>&1; do sleep 0.3; done",
        f"rosrun psr_hero hero_bridge.py _host:=sim _port:=11312 _noise:={int(spec.noise)} >/logs/bridge.log 2>&1 &",
        "until rostopic list 2>/dev/null | grep -q /hero_0/odom; do sleep 0.3; done",
    ]
    for side in ("blue", "red"):
        for name, params in games.NODES[spec.game][side]:
            args = [f"/teams/{side}/{spec.game}.py", f"__name:={name}", *games.ros_args(params)]
            cmd = " ".join(shlex.quote(a) for a in ["python3", "/ws/src/psr_hero/scripts/run_file.py", *args])
            lines.append(f"(echo '--- {name}'; {cmd}) >>/logs/{side}.log 2>&1 &")
    lines.append("touch /logs/.started")
    lines.append("wait")
    return "\n".join(lines)


def cleanup(spec: Spec) -> None:
    for c in (f"hero-league-sim-{spec.id}", f"hero-league-ros-{spec.id}"):
        docker("rm", "-f", c, check=False)
    docker("network", "rm", f"hero-league-{spec.id}", check=False)


def play(spec: Spec, out: Path, on_live=None) -> dict:
    """Play the match; logs go to out/. Returns {'blue', 'red', 'winner', 'sim_time', 'wall'}.

    on_live(port or None) is called when the live view becomes available and when it ends.
    Raises SystemFailure when the match cannot be played.
    """
    out.mkdir(parents=True, exist_ok=True)
    sim, ros, net = f"hero-league-sim-{spec.id}", f"hero-league-ros-{spec.id}", f"hero-league-{spec.id}"
    t_wall = time.monotonic()
    cleanup(spec)
    try:
        docker("network", "create", "--internal", "--label", LABEL, net)
        docker("create", "--name", sim, "--label", LABEL, "-p", "127.0.0.1::8000",
               "-v", f"{ROOT / 'sim'}:/app/sim:ro", "-v", "hero-sim-cache:/root/.cache",
               SIM_IMAGE, "python", "-m", "psr_sim", "--scenario", spec.game,
               "--robots", str(games.ROBOTS[spec.game]), "--http-port", "8000", "--seed", str(spec.seed))
        docker("network", "connect", "--alias", "sim", net, sim)
        docker("start", sim)
        port = int(docker("port", sim, "8000/tcp").split(":")[-1])
        deadline = time.monotonic() + STARTUP_S
        while not (http_json(port, "/layout") or {}).get("scenario"):
            if time.monotonic() > deadline:
                raise SystemFailure("the simulator did not start")
            time.sleep(1)

        docker("run", "-d", "--name", ros, "--label", LABEL, "--network", net,
               "-v", f"{ROOT / 'ros_ws'}:/ws", "-v", f"{out.resolve()}:/logs",
               "-v", f"{spec.blue_dir.resolve()}:/teams/blue:ro", "-v", f"{spec.red_dir.resolve()}:/teams/red:ro",
               ROS_IMAGE, "/ros-entrypoint.sh", "bash", "-c", ros_script(spec))
        deadline = time.monotonic() + 120
        while not (out / ".started").exists():
            if time.monotonic() > deadline:
                raise SystemFailure("ROS did not start")
            if "true" not in docker("inspect", "-f", "{{.State.Running}}", ros, check=False):
                raise SystemFailure("the ROS container stopped")
            time.sleep(0.5)
        time.sleep(WARMUP_S)

        http_json(port, "/reset", b"")  # kick-off: score 0 x 0, robots at the start poses
        time.sleep(0.5)
        t0 = None
        if on_live:
            on_live(port)
        wall_limit = time.monotonic() + 3 * spec.duration + 60  # even on a slow machine
        blue = red = 0
        elapsed = 0.0
        while True:
            state = http_json(port, "/state")
            if state is None or "game" not in state:
                if time.monotonic() > wall_limit:
                    raise SystemFailure("the simulator stopped answering")
                time.sleep(0.5)
                continue
            if t0 is None:
                t0 = state["t"]
            elapsed = state["t"] - t0
            blue, red = games.score(spec.game, state["game"])
            if elapsed >= spec.duration or (spec.first_to and max(blue, red) >= spec.first_to):
                break
            if time.monotonic() > wall_limit:
                raise SystemFailure("the match took too long (the simulator is slower than real time)")
            time.sleep(0.5)
        return {"blue": blue, "red": red, "winner": games.outcome(blue, red),
                "sim_time": round(elapsed, 1), "wall": round(time.monotonic() - t_wall, 1)}
    finally:
        if on_live:
            on_live(None)
        (out / "sim.log").write_text(docker("logs", sim, timeout=30, check=False) if _exists(sim) else "", encoding="utf-8")
        cleanup(spec)


def _exists(container: str) -> bool:
    return subprocess.run(["docker", "inspect", container], capture_output=True).returncode == 0


def crashed(log: Path) -> bool:
    """True when a team's log shows a Python traceback."""
    try:
        return "Traceback (most recent call last)" in log.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False


def remove_leftovers() -> None:
    """Containers and networks of matches interrupted by a previous run of the league."""
    for c in docker("ps", "-aq", "--filter", f"label={LABEL}", check=False).split():
        docker("rm", "-f", c, check=False)
    for n in docker("network", "ls", "-q", "--filter", f"label={LABEL}", check=False).split():
        docker("network", "rm", n, check=False)
