import json
import math

import pytest

from psr_sim.scenarios import SCENARIOS
from psr_sim.scenarios.ctf import BASE_X, HOLD_TIME, ROUND_TIME, CaptureTheFlag
from psr_sim.scenarios.goto import REACH_RADIUS, Goto
from psr_sim.scenarios.soccer import FIELD_L, GOAL_W, Soccer
from psr_sim.scenarios.sumo import RING_RADIUS, Sumo
from psr_sim.scenarios.sumo import ROUND_TIME as SUMO_ROUND_TIME


def robot(x, y, yaw=0.0):
    return {"x": x, "y": y, "yaw": yaw}


def poses(sc):
    return [robot(p.x, p.y, p.yaw) for p in sc.spawn()]


ALL = [(name, n) for name, cls in sorted(SCENARIOS.items()) for n in cls.robots_allowed]


def test_registry():
    assert set(SCENARIOS) == {"avoid", "goto", "ctf", "sumo", "soccer"}


@pytest.mark.parametrize("name,n", ALL)
def test_layout_and_spawn(name, n):
    sc = SCENARIOS[name](n, seed=0)
    layout = json.loads(json.dumps(sc.layout()))
    assert layout["scenario"] == name
    assert layout["version"]
    assert len(layout["colors"]) == n
    assert len(sc.spawn()) == n
    arena = sc.arena
    for p in sc.spawn():
        if arena["shape"] == "circle":
            assert math.hypot(p.x, p.y) < arena["r"]
        else:
            assert abs(p.x) < arena["w"] / 2 and abs(p.y) < arena["h"] / 2
    json.dumps(sc.public())
    assert isinstance(sc.scoreboard(), str)


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_rejects_wrong_robot_count(name):
    with pytest.raises(ValueError):
        SCENARIOS[name](7)


def test_texts_are_english():
    texts = [cls(None, 0).title for cls in SCENARIOS.values()]
    texts += [cls(None, 0).scoreboard() for cls in SCENARIOS.values()]
    for t in texts:
        assert t.isascii(), t


# --- goto ---------------------------------------------------------------------------

def test_goto_counts_a_goal_and_draws_a_far_one():
    sc = Goto(1, seed=2)
    gx, gy = sc.goal_xy[0]
    sc.t = 3.0
    sc.referee([robot(gx + REACH_RADIUS / 2, gy)], None)
    assert sc.reached == [1]
    assert sc.public()["last_goal_time"] == [3.0]
    nx, ny = sc.goal_xy[0]
    assert math.hypot(nx - gx, ny - gy) > 0.5


def test_goto_set_goal_is_clamped():
    sc = Goto(2, seed=0)
    sc.set_goal(1, 5.0, -5.0)
    assert sc.goal_xy[1] == pytest.approx((0.95, -0.95))
    sc.set_goal(9, 0.0, 0.0)  # unknown robot: ignored


# --- sumo ---------------------------------------------------------------------------

def test_sumo_win_draw_and_timeout():
    sc = Sumo(2, seed=0)
    assert sc.referee([robot(0.0, 0.0), robot(0.0, 0.1)], None) is None
    ev = sc.referee([robot(0.0, 0.0), robot(RING_RADIUS + 0.01, 0.0)], None)
    assert ev and "hero_0 wins" in ev.message and sc.wins == [1, 0]
    ev = sc.referee([robot(-RING_RADIUS - 0.01, 0.0), robot(RING_RADIUS + 0.01, 0.0)], None)
    assert ev and ev.message == "Draw" and sc.draws == 1
    sc.t = SUMO_ROUND_TIME + 1.0
    ev = sc.referee([robot(0.0, 0.0), robot(0.1, 0.0)], None)
    assert ev and "time" in ev.message and sc.draws == 2
    assert len(ev.poses) == 2


# --- soccer -------------------------------------------------------------------------

def test_soccer_goals():
    sc = Soccer(6, seed=0)
    bots = poses(sc)
    assert sc.referee(bots, {"x": 0.0, "y": 0.0}) is None
    ev = sc.referee(bots, {"x": FIELD_L / 2 + 0.01, "y": 0.0})
    assert ev and ev.message == "Goal for blue!" and sc.score == [1, 0]
    ev = sc.referee(bots, {"x": -FIELD_L / 2 - 0.01, "y": GOAL_W / 2 - 0.01})
    assert ev and ev.message == "Goal for red!" and sc.score == [1, 1]
    assert sc.referee(bots, {"x": FIELD_L / 2 + 0.01, "y": GOAL_W / 2 + 0.05}) is None  # beside the goal
    assert sc.public()["blue"] == 1 and sc.public()["red"] == 1


# --- capture the flag ---------------------------------------------------------------

def ctf_far_apart():
    """Four robots, each on its own side, far from everything."""
    return [robot(-0.3, 0.6), robot(-0.3, -0.6), robot(0.3, 0.6), robot(0.3, -0.6)]


def test_ctf_teams():
    sc = CaptureTheFlag(4, seed=0)
    assert [sc.team_of(i) for i in range(4)] == [0, 0, 1, 1]
    assert sc.teams() == ["blue", "blue", "red", "red"]
    assert [CaptureTheFlag(2).team_of(i) for i in range(2)] == [0, 1]


def test_ctf_pickup_and_score():
    sc = CaptureTheFlag(4, seed=0)
    bots = ctf_far_apart()
    bots[0] = robot(BASE_X - 0.02, 0.0)  # blue attacker on the red flag
    assert sc.referee(bots, None) is None
    assert sc.carrier[1] == 0 and sc.public()["carrying"][0]
    bots[0] = robot(-BASE_X + 0.05, 0.0)  # back home with it
    ev = sc.referee(bots, None)
    assert ev and ev.message == "Point for blue!" and sc.score == [1, 0]
    assert sc.carrier == [None, None]


def test_ctf_hold_returns_the_flag():
    sc = CaptureTheFlag(4, seed=0)
    bots = ctf_far_apart()
    bots[0] = robot(BASE_X - 0.02, 0.0)
    sc.referee(bots, None)  # hero_0 carries the red flag
    sc.t = 1.0
    bots[0] = robot(0.3, 0.0)
    bots[3] = robot(0.35, 0.0)  # red defender touches it in the red half
    sc.referee(bots, None)
    assert sc.held(0) and not sc.held(3)
    assert sc.carrier[1] is None and sc.flag_xy[1] == (BASE_X, 0.0)
    assert "hero_3 holds hero_0" in sc.notice()
    sc.t = 1.0 + HOLD_TIME + 0.1
    assert not sc.held(0)
    sc.referee(bots, None)  # still immune right after the release
    assert not sc.held(0)


def test_ctf_no_hold_in_the_opponent_half():
    sc = CaptureTheFlag(4, seed=0)
    bots = ctf_far_apart()
    bots[0] = robot(-0.3, 0.0)
    bots[3] = robot(-0.25, 0.0)  # red defender visits the blue half and touches hero_0
    sc.referee(bots, None)
    assert sc.held(3) and not sc.held(0)


def test_ctf_round_timeout():
    sc = CaptureTheFlag(2, seed=0)
    sc.t = ROUND_TIME + 0.5
    ev = sc.referee([robot(-0.3, 0.6), robot(0.3, -0.6)], None)
    assert ev and "Draw" in ev.message
