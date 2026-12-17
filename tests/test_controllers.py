"""The example, baseline and template nodes, run without ROS (pure compute methods)."""
import math
import random

import pytest

V_MAX, W_MAX = 0.20, 4.0
FREE = [0.5] * 8


def within_limits(v, w):
    return math.isfinite(v) and math.isfinite(w) and abs(v) <= V_MAX + 1e-9 and abs(w) <= W_MAX + 1e-9


def test_avoid_example(load_node):
    node = load_node("avoid_example", robot=0)
    v, w = node.compute_command(FREE)
    assert v > 0.05 and w == pytest.approx(0.0)
    left = list(FREE)
    left[5] = 0.12  # obstacle 45 degrees to the left
    v, w = node.compute_command(left)
    assert w < 0.0  # turns right
    v, w = node.compute_command([0.06 if k == 4 else 0.5 for k in range(8)])
    assert v < 0.05  # slows down in front of an obstacle


def test_goto_example(load_node):
    node = load_node("goto_example", robot=0)
    v, w = node.compute_command((0.0, 0.0, 0.0), (0.5, 0.0))
    assert v > 0.0 and w == pytest.approx(0.0)
    v, w = node.compute_command((0.0, 0.0, 0.0), (0.0, 0.5))
    assert w > 0.0 and within_limits(v, w)


@pytest.mark.parametrize("script,call", [
    ("avoid_template", lambda n: n.compute_command(FREE)),
    ("goto_template", lambda n: n.compute_command((0, 0, 0), (1, 1))),
    ("sumo_template", lambda n: n.compute_command((0, 0, 0), (0.2, 0, 0), 0.0, 0.0)),
    ("ctf_template", lambda n: n.compute_command((0, 0, 0), [(0.3, 0, 0)], (0.6, 0), (-0.6, 0), False)),
    ("soccer_template", lambda n: n.compute_commands({i: (0, 0, 0) for i in range(6)}, (0, 0))),
])
def test_templates_run_and_stand_still(load_node, script, call):
    out = call(load_node(script, robot=0, team="blue", opponent=1, opponents=[1]))
    if isinstance(out, list):
        assert out == [(0.0, 0.0)] * 3
    else:
        assert out == (0.0, 0.0)


def test_sumo_baseline(load_node):
    node = load_node("sumo_baseline", robot=0, opponent=1)
    rng = random.Random(0)
    for _ in range(200):
        me = (rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(-3, 3))
        opp = (rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), 0.0)
        assert within_limits(*node.compute_command(me, opp, 0.0, rng.uniform(0, 100)))
    v, w = node.compute_command((0.36, 0.0, 0.0), (0.0, 0.2, 0.0), 0.0, 0.0)  # at the edge, facing out
    assert v == pytest.approx(0.0, abs=1e-6) and abs(w) > 1.0  # turns back first


def test_soccer_baseline(load_node):
    for team, first in (("blue", 0), ("red", 3)):
        node = load_node("soccer_baseline", team=team)
        assert node.ids == [first, first + 1, first + 2]
        rng = random.Random(1)
        for _ in range(100):
            poses = {i: (rng.uniform(-0.9, 0.9), rng.uniform(-0.6, 0.6), rng.uniform(-3, 3)) for i in range(6)}
            cmds = node.compute_commands(poses, (rng.uniform(-0.9, 0.9), rng.uniform(-0.6, 0.6)))
            assert len(cmds) == 3 and all(within_limits(v, w) for v, w in cmds)


def test_ctf_baseline_roles(load_node):
    attacker = load_node("ctf_baseline", robot=0, team="blue", role="attacker", opponents=[2, 3])
    v, w = attacker.compute_command((0.0, 0.0, 0.0), [(0.3, 0.5, 0.0)], (0.62, 0.0), (-0.62, 0.0), False)
    assert v > 0.0 and w == pytest.approx(0.0)  # straight at the red flag
    v, w = attacker.compute_command((0.0, 0.0, 0.0), [(0.3, 0.5, 0.0)], (0.0, 0.0), (-0.62, 0.0), True)
    assert v == pytest.approx(0.0, abs=1e-6) and abs(w) > 0.0  # carrying: turns back home
    defender = load_node("ctf_baseline", robot=1, team="blue", role="defender", opponents=[2, 3])
    intruder = (-0.4, 0.2, 0.0)
    v, w = defender.compute_command((-0.4, 0.0, math.pi / 2), [intruder, (0.5, 0.0, 0.0)],
                                    (0.62, 0.0), (-0.62, 0.0), False)
    assert v > 0.0 and w == pytest.approx(0.0, abs=1e-6)  # chases the intruder straight ahead
