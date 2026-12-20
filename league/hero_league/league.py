"""The league: keeps the teams' versions up to date, schedules round robins and keeps the table.

Everything the web page shows is in the data folder, so the league can be stopped and
started again without losing results:

    <data>/<mode>/matches.jsonl        one line per match (mode: league or final)
    <data>/<mode>/matches/<id>/        blue.log, red.log, sim.log of that match
    <data>/repos/, <data>/snapshots/   Git clones and the frozen files of every version
"""

from __future__ import annotations

import itertools
import json
import random
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

from . import match
from .config import Config
from .repos import Fetcher, Version


def table(matches: list[dict], teams: list[str], game_list: list[str], points: dict) -> list[dict]:
    """Standings: per team and game, played / won / drawn / lost, points and the score
    (wins + draws/2) / played. Matches that failed for system reasons do not count."""
    rows = {t: {"team": t, "points": 0, "games": {g: {"n": 0, "w": 0, "d": 0, "l": 0, "points": 0} for g in game_list}}
            for t in teams}
    for m in matches:
        if m.get("status") != "done" or m["game"] not in game_list:
            continue
        for side in ("blue", "red"):
            team = m[side]
            if team not in rows:
                continue
            g = rows[team]["games"][m["game"]]
            g["n"] += 1
            res = "d" if m["winner"] == "draw" else "w" if m["winner"] == side else "l"
            g[res] += 1
            pts = points[{"w": "win", "d": "draw", "l": "loss"}[res]]
            g["points"] += pts
            rows[team]["points"] += pts
    for r in rows.values():
        for g in r["games"].values():
            g["score"] = round((g["w"] + g["d"] / 2) / g["n"], 3) if g["n"] else None
    return sorted(rows.values(), key=lambda r: -r["points"])


def schedule(teams: list[str], game_list: list[str], cycle: int) -> list[tuple[str, str, str]]:
    """One round robin: (game, blue, red) for every pair and game; sides swap every cycle."""
    jobs = []
    for k, (a, b) in enumerate(itertools.combinations(teams, 2)):
        for g in game_list:
            jobs.append((g, b, a) if (cycle + k) % 2 else (g, a, b))
    return jobs


class League:
    def __init__(self, cfg: Config, final: bool = False):
        self.cfg = cfg
        self.final = final
        self.data = (cfg.base / cfg.data).resolve()
        self.dir = self.data / ("final" if final else "league")
        (self.dir / "matches").mkdir(parents=True, exist_ok=True)
        self.fetcher = Fetcher(cfg, self.data, final=final)
        self.lock = threading.Lock()
        self.versions: dict[str, Version] = {}
        self.fetch_errors: dict[str, str] = {}
        self.last_poll = 0.0
        self.matches: list[dict] = self._load()
        self.running: dict[str, dict] = {}  # match id -> match (with 'port' once live)
        self.cycle = 1 + max((m.get("cycle", 0) for m in self.matches), default=0)
        self.done = False
        self.started = time.time()

    # --- persistence ---------------------------------------------------------------

    def _load(self) -> list[dict]:
        f = self.dir / "matches.jsonl"
        if not f.exists():
            return []
        return [json.loads(line) for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]

    def _save(self, m: dict) -> None:
        with self.lock:
            self.matches.append(m)
            with open(self.dir / "matches.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(m) + "\n")

    # --- versions --------------------------------------------------------------------

    def poll(self) -> None:
        for team in self.cfg.teams:
            try:
                v = self.fetcher.fetch(team)
                with self.lock:
                    old = self.versions.get(team.slug)
                    self.versions[team.slug] = v
                    self.fetch_errors.pop(team.slug, None)
                if old is None or old.rev != v.rev:
                    bad = {g: e for g, e in v.checks.items() if e}
                    note = f" (check failed: {', '.join(bad)})" if bad else ""
                    print(f"[league] {team.name}: version {v.rev}{note}", flush=True)
            except Exception as e:  # noqa: BLE001 (a failing team must not stop the league)
                with self.lock:
                    self.fetch_errors[team.slug] = str(e)
                print(f"[league] {team.name}: {e}", flush=True)
        self.last_poll = time.time()

    def poll_forever(self) -> None:
        while not self.done:
            time.sleep(self.cfg.poll_seconds)
            if not self.final:
                self.poll()

    # --- matches ---------------------------------------------------------------------

    def _next_id(self) -> str:
        with self.lock:
            self._counter = getattr(self, "_counter", len(self.matches)) + 1
            return f"{self._counter:05d}"

    def play(self, game: str, blue: str, red: str) -> None:
        with self.lock:
            vb, vr = self.versions.get(blue), self.versions.get(red)
        m = {"id": self._next_id(), "cycle": self.cycle, "game": game, "blue": blue, "red": red,
             "blue_rev": vb.rev if vb else None, "red_rev": vr.rev if vr else None,
             "start": time.time()}
        ok_b, ok_r = bool(vb and vb.ok(game)), bool(vr and vr.ok(game))
        if not (ok_b and ok_r):
            if not self.final:
                return  # in the league a team without a valid file simply waits for its next version
            # in the final a missing or invalid file loses the match
            m.update(status="done", forfeit=[s for s, ok in (("blue", ok_b), ("red", ok_r)) if not ok],
                     blue_score=0, red_score=0, winner="draw" if not (ok_b or ok_r) else ("blue" if ok_b else "red"))
            self._save(m)
            return
        out = self.dir / "matches" / m["id"]
        spec = match.Spec(id=m["id"], game=game, blue=blue, red=red, blue_dir=vb.folder, red_dir=vr.folder,
                          seed=random.randrange(1 << 30), duration=float(self.cfg.duration[game]),
                          first_to=self.cfg.sumo_first_to if game == "sumo" else None, noise=bool(self.cfg.noise))

        def live(port):
            with self.lock:
                if port is None:
                    self.running.pop(m["id"], None)
                else:
                    self.running[m["id"]] = {**m, "port": port}

        with self.lock:
            self.running[m["id"]] = dict(m)
        try:
            r = match.play(spec, out, on_live=live)
            m.update(status="done", blue_score=r["blue"], red_score=r["red"], winner=r["winner"],
                     sim_time=r["sim_time"], wall=r["wall"],
                     errors=[s for s in ("blue", "red") if match.crashed(out / f"{s}.log")])
            print(f"[league] {m['id']} {game}: {blue} {r['blue']} x {r['red']} {red}", flush=True)
        except match.SystemFailure as e:
            m.update(status="error", reason=str(e))
            print(f"[league] {m['id']} {game}: not played ({e})", flush=True)
        except Exception as e:  # noqa: BLE001
            m.update(status="error", reason=f"league error: {e}")
            traceback.print_exc()
        finally:
            with self.lock:
                self.running.pop(m["id"], None)
        m["end"] = time.time()
        self._save(m)

    def run(self) -> None:
        match.remove_leftovers()
        self.poll()
        threading.Thread(target=self.poll_forever, daemon=True).start()
        slugs = [t.slug for t in self.cfg.teams]
        with ThreadPoolExecutor(max_workers=max(1, int(self.cfg.workers))) as pool:
            while True:
                jobs = schedule(slugs, list(self.cfg.games), self.cycle)
                print(f"[league] cycle {self.cycle}: {len(jobs)} matches", flush=True)
                list(pool.map(lambda j: self.play(*j), jobs))
                if self.final:
                    break
                self.cycle += 1
                if not any(m.get("cycle") == self.cycle - 1 and m.get("status") == "done" for m in self.matches):
                    time.sleep(self.cfg.poll_seconds)  # nothing could be played: wait for new versions
        self.done = True
        print("[league] final finished; the page stays online (Ctrl-C to stop)", flush=True)

    # --- what the web page shows -------------------------------------------------------

    def snapshot(self) -> dict:
        with self.lock:
            matches = list(self.matches)
            running = [{**{k: v for k, v in m.items() if k != "port"}, "live": "port" in m} for m in self.running.values()]
            versions = dict(self.versions)
            errors = dict(self.fetch_errors)
        teams = []
        for t in self.cfg.teams:
            v = versions.get(t.slug)
            teams.append({
                "slug": t.slug, "name": t.name, "podium": t.podium,
                "source": "baseline" if t.baseline else ("folder" if t.path else "git"),
                "rev": v.rev if v else None, "when": v.when if v else None, "message": v.message if v else None,
                "checks": v.checks if v else {}, "error": errors.get(t.slug),
            })
        return {
            "title": self.cfg.title, "mode": "final" if self.final else "league", "done": self.done,
            "games": list(self.cfg.games), "cycle": self.cycle, "started": self.started, "last_poll": self.last_poll,
            "poll_seconds": self.cfg.poll_seconds, "duration": self.cfg.duration,
            "teams": teams,
            "table": table(matches, [t.slug for t in self.cfg.teams], list(self.cfg.games), self.cfg.points),
            "running": running,
            "matches": matches[-300:][::-1],
            "total_matches": len(matches),
        }

    def live_port(self, match_id: str | None) -> int | None:
        with self.lock:
            live = [m for m in self.running.values() if "port" in m]
        if match_id:
            live = [m for m in live if m["id"] == match_id]
        return live[-1]["port"] if live else None
