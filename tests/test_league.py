"""League server: checks, configuration, schedule and standings (no Docker, no Git server)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "league"))

from hero_league import check, config, games  # noqa: E402
from hero_league.league import schedule, table  # noqa: E402
from hero_league.repos import Fetcher  # noqa: E402

SCRIPTS = ROOT / "ros_ws" / "src" / "psr_hero" / "scripts"


@pytest.mark.parametrize("script", sorted(p.name for p in SCRIPTS.glob("*_baseline.py")) +
                         sorted(p.name for p in SCRIPTS.glob("*_template.py")))
def test_shipped_controllers_pass_the_check(script):
    assert check.check_file(SCRIPTS / script).ok


@pytest.mark.parametrize("source, error", [
    ("import subprocess\n", "subprocess"),
    ("from socket import socket\n", "socket"),
    ("import torch\n", "torch"),
    ("import os\nos.system('ls')\n", "os.system"),
    ("exec('1')\n", "exec"),
    ("x = (y := 1)\nmatch x:\n    case 1: pass\n", "syntax error"),  # Python 3.10 syntax, Noetic has 3.8
])
def test_check_refuses(source, error):
    rep = check.check_source(source)
    assert not rep.ok and error in " ".join(rep.errors)


def test_check_accepts_the_allowed_imports():
    src = ("import math, json, base64\nimport numpy as np\nimport rospy\n"
           "from nav_msgs.msg import Odometry\nfrom psr_hero.utils import V_MAX\n")
    assert check.check_source(src).ok


def test_check_folder_reports_missing_files(tmp_path):
    (tmp_path / "sumo.py").write_text("import math\n")
    reps = check.check_folder(tmp_path)
    assert reps["sumo"].ok and not reps["ctf"].ok and "missing" in reps["ctf"].errors[0]


def test_schedule_plays_every_pair_once_per_game_and_swaps_sides():
    teams = ["a", "b", "c", "d"]
    c1, c2 = schedule(teams, ["sumo", "ctf"], 1), schedule(teams, ["sumo", "ctf"], 2)
    assert len(c1) == 6 * 2
    pairs = {frozenset(j[1:]) for j in c1 if j[0] == "sumo"}
    assert pairs == {frozenset(p) for p in [("a", "b"), ("a", "c"), ("a", "d"), ("b", "c"), ("b", "d"), ("c", "d")]}
    assert all((g, r, b) in c2 for g, b, r in c1)


def test_table_points_and_score():
    pts = {"win": 3, "draw": 1, "loss": 0}
    ms = [
        {"status": "done", "game": "sumo", "blue": "a", "red": "b", "winner": "blue"},
        {"status": "done", "game": "sumo", "blue": "b", "red": "a", "winner": "draw"},
        {"status": "error", "game": "sumo", "blue": "a", "red": "b"},  # not counted
    ]
    rows = {r["team"]: r for r in table(ms, ["a", "b"], ["sumo"], pts)}
    assert rows["a"]["points"] == 4 and rows["b"]["points"] == 1
    assert rows["a"]["games"]["sumo"] == {"n": 2, "w": 1, "d": 1, "l": 0, "points": 4, "score": 0.75}


def test_score_reads_the_referee_state():
    assert games.score("sumo", {"wins": [2, 1], "draws": 0}) == (2, 1)
    assert games.score("ctf", {"score": [0, 3]}) == (0, 3)
    assert games.score("soccer", {"blue": 1, "red": 1}) == (1, 1)
    assert games.outcome(1, 1) == "draw" and games.outcome(0, 2) == "red"


def test_nodes_match_the_launch_files():
    assert sum(len(n) for n in games.NODES["ctf"].values()) == games.ROBOTS["ctf"]
    assert games.ros_args({"robot": 0, "opponents": [2, 3]}) == ["_robot:=0", "_opponents:=[2, 3]"]


def test_example_config_loads():
    cfg = config.load(ROOT / "league" / "league.example.json")
    assert [t.slug for t in cfg.teams] == ["team-a", "team-b", "baseline"]
    assert cfg.duration["sumo"] == 120 and cfg.points["win"] == 3


def test_config_rejects_a_team_with_two_sources(tmp_path):
    f = tmp_path / "l.json"
    f.write_text(json.dumps({"teams": [{"name": "x", "repo": "r", "baseline": True}, {"name": "y", "baseline": True}]}))
    with pytest.raises(ValueError):
        config.load(f)


def test_fetch_from_git_snapshots_the_folder(tmp_path):
    repo = tmp_path / "repo"
    (repo / "final-project").mkdir(parents=True)
    (repo / "final-project" / "sumo.py").write_text((SCRIPTS / "sumo_baseline.py").read_text())
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-qm", "v1"], check=True)
    f = tmp_path / "l.json"
    f.write_text(json.dumps({"games": ["sumo", "ctf"], "folder": "final-project",
                             "teams": [{"name": "A", "repo": f"file://{repo}"}, {"name": "B", "baseline": True}]}))
    cfg = config.load(f)
    fetcher = Fetcher(cfg, tmp_path / "data")
    v = fetcher.fetch(cfg.teams[0])
    assert v.message == "v1" and v.ok("sumo") and not v.ok("ctf")
    assert (v.folder / "sumo.py").is_file()
    b = fetcher.fetch(cfg.teams[1])
    assert b.ok("sumo") and b.ok("ctf")
