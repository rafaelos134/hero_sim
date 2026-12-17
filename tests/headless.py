#!/usr/bin/env python3
"""Run the example and baseline controllers against the simulator without ROS.

The ROS modules are replaced by stubs and only the pure `compute_command(s)`
methods are used, so this checks the control logic and the physics quickly
(the simulator runs faster than real time). It does not test the bridge.
It needs Genesis (the .venv of ./run.sh native, or the simulator image).

    python tests/headless.py avoid --seconds 120
    python tests/headless.py sumo --sumo0 sumo_template --sumo1 sumo_baseline
    python tests/headless.py soccer --red idle
"""
from __future__ import annotations

import argparse
import importlib.util
import math
import sys
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "ros_ws" / "src" / "psr_hero" / "scripts"
sys.path.insert(0, str(ROOT / "sim"))
sys.path.insert(0, str(ROOT / "ros_ws" / "src" / "psr_hero" / "src"))

for name in ("rospy", "geometry_msgs", "geometry_msgs.msg", "nav_msgs", "nav_msgs.msg",
             "sensor_msgs", "sensor_msgs.msg", "std_msgs", "std_msgs.msg"):
    sys.modules[name] = MagicMock()
sys.modules["rospy"].get_time = lambda: 0.0

DEFAULTS = {
    "avoid": "avoid_example", "goto": "goto_example",
    "ctf0": "ctf_baseline", "ctf1": "ctf_baseline",
    "sumo0": "sumo_baseline", "sumo1": "sumo_baseline",
    "blue": "soccer_baseline", "red": "soccer_baseline",
}


class Idle:
    """Opponent that never moves (handy to check that a controller can win)."""

    def compute_command(self, *args):
        return 0.0, 0.0

    def compute_commands(self, *args):
        return [(0.0, 0.0)] * 3


def load(script: str, params: dict | None = None):
    """Instantiate the node class of a script without touching ROS."""
    if script == "idle":
        return Idle()
    spec = importlib.util.spec_from_file_location(script, SCRIPTS / f"{script}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["rospy"].get_param = lambda key, default=None: (params or {}).get(key.lstrip("~"), default)
    spec.loader.exec_module(module)
    classes = [c for c in vars(module).values() if isinstance(c, type) and c.__module__ == script]
    return classes[0]()


def make_nodes(sc, choice: dict) -> list:
    """Controller objects for scenario `sc`; `choice` overrides DEFAULTS (script names or 'idle')."""
    c = {**DEFAULTS, **{k: v for k, v in choice.items() if v}}
    n = sc.n
    if sc.name in ("avoid", "goto"):
        return [load(c[sc.name], {"robot": i}) for i in range(n)]
    if sc.name == "ctf":
        nodes = []
        for i in range(n):
            team = sc.team_of(i)
            nodes.append(load(c["ctf0"] if team == 0 else c["ctf1"], {
                "robot": i, "team": ("blue", "red")[team],
                "role": "defender" if n == 4 and i % 2 == 1 else "attacker",
                "opponents": [k for k in range(n) if sc.team_of(k) != team],
            }))
        return nodes
    if sc.name == "sumo":
        return [load(c["sumo0"], {"robot": 0, "opponent": 1}), load(c["sumo1"], {"robot": 1, "opponent": 0})]
    return [load(c["blue"], {"team": "blue"}), load(c["red"], {"team": "red"})]


def drive(world, nodes, st) -> None:
    """Feed the state of one tick to the controllers and send their commands to the world."""
    sc = world.scenario
    if world.pending is not None:  # the referee froze the game
        return
    bots = st["robots"]
    poses = [(r["x"], r["y"], r["yaw"]) for r in bots]
    n = sc.n
    if sc.name == "avoid":
        for i, node in enumerate(nodes):
            world.set_cmd(i, *node.compute_command(bots[i]["ranges"]))
    elif sc.name == "goto":
        goals = sc.goals()
        for i, node in enumerate(nodes):
            world.set_cmd(i, *node.compute_command(poses[i], goals[i]))
    elif sc.name == "ctf":
        flags, carrying = sc.flags(), st["game"]["carrying"]
        for i in range(n):
            team = sc.team_of(i)
            enemy, own = flags[1 - team], flags[team]
            foes = [poses[k] for k in range(n) if sc.team_of(k) != team]
            world.set_cmd(i, *nodes[i].compute_command(poses[i], foes, (enemy["x"], enemy["y"]),
                                                       (own["x"], own["y"]), carrying[i]))
    elif sc.name == "sumo":
        for i in (0, 1):
            world.set_cmd(i, *nodes[i].compute_command(poses[i], poses[1 - i], bots[i]["v"], world.t))
    else:
        ball = (st["puck"]["x"], st["puck"]["y"])
        table = dict(enumerate(poses))
        for node, ids in ((nodes[0], (0, 1, 2)), (nodes[1], (3, 4, 5))):
            for i, (v, w) in zip(ids, node.compute_commands(table, ball)):
                world.set_cmd(i, v, w)


def main() -> None:
    from psr_sim.scenarios import SCENARIOS
    from psr_sim.world import World

    p = argparse.ArgumentParser()
    p.add_argument("scenario", choices=sorted(SCENARIOS))
    p.add_argument("--robots", type=int, default=None)
    p.add_argument("--seconds", type=float, default=60.0)
    p.add_argument("--seed", type=int, default=1)
    for key in ("ctf0", "ctf1", "sumo0", "sumo1", "blue", "red"):
        p.add_argument(f"--{key}", default=None, help=f"script for this side (default {DEFAULTS[key]}, or 'idle')")
    args = p.parse_args()

    sc = SCENARIOS[args.scenario](args.robots, args.seed)
    world = World(sc)
    nodes = make_nodes(sc, vars(args))
    n = sc.n

    min_range = [9.0] * n
    travelled = [0.0] * n
    last = None
    t_next_report = 10.0
    while world.t < args.seconds:
        st = world.tick()
        poses = [(r["x"], r["y"]) for r in st["robots"]]
        if last:
            for i in range(n):
                travelled[i] += math.hypot(poses[i][0] - last[i][0], poses[i][1] - last[i][1])
        last = poses
        for i, r in enumerate(st["robots"]):
            min_range[i] = min(min_range[i], min(r["ranges"]))
        drive(world, nodes, st)
        if world.t >= t_next_report:
            t_next_report += 10.0
            print(f"t={world.t:5.0f}s game={st['game']} {st['message']}", flush=True)

    print("final:", world.last["game"])
    print("min lidar range per robot (0.037 = touching):", [round(m, 3) for m in min_range])
    print("distance travelled (m):", [round(d, 1) for d in travelled])
    world.close()


if __name__ == "__main__":
    main()
