"""League configuration (a JSON file; start from league/league.example.json)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .games import ROBOTS

DEFAULTS = {
    "title": "hero_sim league",
    "games": ["sumo", "ctf", "soccer"],
    "folder": "",  # folder inside each repository with sumo.py, ctf.py, soccer.py ("" = top level)
    "branch": "main",
    "final_tag": "final",
    "poll_seconds": 60,
    "duration": {"sumo": 120, "ctf": 90, "soccer": 90},  # simulated seconds per match
    "sumo_first_to": 2,  # a sumo match ends as soon as a robot wins this many rounds
    "noise": True,
    "workers": 1,  # matches played at the same time (each uses about one CPU core)
    "host": "127.0.0.1",
    "port": 8800,
    "data": "league_data",
    "points": {"win": 3, "draw": 1, "loss": 0},
}


@dataclass
class Team:
    name: str
    slug: str
    repo: str | None = None  # git URL (https or ssh)
    path: str | None = None  # or a local folder
    baseline: bool = False  # or the baselines of psr_hero
    branch: str | None = None
    podium: bool = True  # False: plays every match but is listed apart (reference agent)


@dataclass
class Config:
    teams: list[Team]
    raw: dict = field(default_factory=dict)
    base: Path = Path(".")

    def __getattr__(self, key):
        raw = self.__dict__.get("raw", {})
        if key in raw:
            return raw[key]
        raise AttributeError(key)


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "team"


def load(path: str | Path) -> Config:
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    raw = {**DEFAULTS, **{k: v for k, v in data.items() if k != "teams"}}
    raw["duration"] = {**DEFAULTS["duration"], **data.get("duration", {})}
    raw["points"] = {**DEFAULTS["points"], **data.get("points", {})}
    for g in raw["games"]:
        if g not in ROBOTS:
            raise ValueError(f"unknown game '{g}' (sumo, ctf, soccer)")
    teams, seen = [], set()
    for t in data.get("teams", []):
        if "name" not in t:
            raise ValueError(f"a team without a name: {t}")
        sources = [k for k in ("repo", "path", "baseline") if t.get(k)]
        if len(sources) != 1:
            raise ValueError(f"team '{t['name']}' needs exactly one of repo, path or baseline")
        slug = slugify(t["name"])
        if slug in seen:
            raise ValueError(f"two teams named '{t['name']}'")
        seen.add(slug)
        teams.append(Team(name=t["name"], slug=slug, repo=t.get("repo"), path=t.get("path"),
                          baseline=bool(t.get("baseline")), branch=t.get("branch"),
                          podium=t.get("podium", True)))
    if len(teams) < 2:
        raise ValueError("the league needs at least two teams")
    return Config(teams=teams, raw=raw, base=path.resolve().parent)
