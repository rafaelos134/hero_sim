"""What the league needs to know about each game: robots, the nodes of each side and the score.

The node parameters mirror the launch files of psr_hero (sumo.launch, ctf.launch,
soccer.launch), so a file that runs with ./run.sh demo runs the same way in the league.
"""

from __future__ import annotations

ROBOTS = {"sumo": 2, "ctf": 4, "soccer": 6}

# side -> nodes: (node name, private parameters)
NODES: dict[str, dict[str, list[tuple[str, dict]]]] = {
    "sumo": {
        "blue": [("sumo_0", {"robot": 0, "opponent": 1})],
        "red": [("sumo_1", {"robot": 1, "opponent": 0})],
    },
    "soccer": {
        "blue": [("soccer_blue", {"team": "blue"})],
        "red": [("soccer_red", {"team": "red"})],
    },
    "ctf": {
        "blue": [("ctf_0", {"robot": 0, "team": "blue", "role": "attacker", "opponents": [2, 3]}),
                 ("ctf_1", {"robot": 1, "team": "blue", "role": "defender", "opponents": [2, 3]})],
        "red": [("ctf_2", {"robot": 2, "team": "red", "role": "attacker", "opponents": [0, 1]}),
                ("ctf_3", {"robot": 3, "team": "red", "role": "defender", "opponents": [0, 1]})],
    },
}


def score(game: str, public: dict) -> tuple[int, int]:
    """(blue, red) from the referee's /game/state of the simulator (state['game'])."""
    if game == "sumo":
        w = public.get("wins", [0, 0])
        return int(w[0]), int(w[1])
    if game == "ctf":
        s = public.get("score", [0, 0])
        return int(s[0]), int(s[1])
    if game == "soccer":
        return int(public.get("blue", 0)), int(public.get("red", 0))
    raise ValueError(f"unknown game '{game}'")


def outcome(blue: int, red: int) -> str:
    """'blue', 'red' or 'draw'."""
    return "blue" if blue > red else "red" if red > blue else "draw"


def ros_args(params: dict) -> list[str]:
    """Private parameters as rosrun arguments (_robot:=0, _opponents:=[2, 3])."""
    out = []
    for k, v in params.items():
        out.append(f"_{k}:={list(v)!r}" if isinstance(v, (list, tuple)) else f"_{k}:={v}")
    return out
