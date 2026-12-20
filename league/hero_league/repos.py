"""Fetch each team's controllers and freeze them in a snapshot folder per version.

A snapshot holds only <game>.py for the games of the league, taken from the configured
folder of the team's repository at one commit. Matches mount the snapshot read-only, so a
push in the middle of a match changes nothing until the next match.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import check
from .config import Config, Team

ROOT = Path(__file__).resolve().parents[2]  # the hero_sim checkout
BASELINES = ROOT / "ros_ws" / "src" / "psr_hero" / "scripts"
GIT_ENV = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}  # a private repo fails instead of asking for a password


@dataclass
class Version:
    """One fetched version of a team: where its files are and what the checks said."""

    rev: str  # commit (12 hex) or content hash for local folders
    when: float  # commit time (or fetch time), unix seconds
    message: str
    folder: Path  # snapshot with <game>.py
    checks: dict = field(default_factory=dict)  # game -> list of errors ([] = ok)

    def ok(self, game: str) -> bool:
        return game in self.checks and not self.checks[game]


def git(*args: str, cwd: Path | None = None, timeout: float = 120) -> str:
    out = subprocess.run(["git", *args], cwd=cwd, env=GIT_ENV, capture_output=True, text=True, timeout=timeout)
    if out.returncode != 0:
        raise RuntimeError((out.stderr or out.stdout).strip().splitlines()[-1] if (out.stderr or out.stdout) else "git failed")
    return out.stdout


class Fetcher:
    def __init__(self, cfg: Config, data: Path, final: bool = False):
        self.cfg = cfg
        self.data = data
        self.final = final

    def fetch(self, team: Team) -> Version:
        """The current version of a team (raises RuntimeError with a short reason on failure)."""
        if team.baseline:
            return self._from_files(team, {g: BASELINES / f"{g}_baseline.py" for g in self.cfg.games}, "baselines of psr_hero")
        if team.path:
            folder = (self.cfg.base / team.path).resolve()
            return self._from_files(team, {g: folder / f"{g}.py" for g in self.cfg.games}, str(folder))
        return self._from_git(team)

    # --- sources ---------------------------------------------------------------

    def _from_git(self, team: Team) -> Version:
        repo = self.data / "repos" / team.slug
        if not (repo / ".git").exists():
            repo.mkdir(parents=True, exist_ok=True)
            git("init", "-q", cwd=repo)
            git("remote", "add", "origin", team.repo, cwd=repo)
        git("remote", "set-url", "origin", team.repo, cwd=repo)
        if self.final:
            ref = f"refs/tags/{self.cfg.final_tag}"
        else:
            ref = f"refs/heads/{team.branch or self.cfg.branch}"
        try:
            git("fetch", "-q", "--depth", "1", "--force", "origin", ref, cwd=repo)
        except RuntimeError as e:
            what = f"tag '{self.cfg.final_tag}'" if self.final else f"branch '{team.branch or self.cfg.branch}'"
            raise RuntimeError(f"could not fetch {what}: {e}") from None
        rev = git("rev-parse", "FETCH_HEAD^{commit}", cwd=repo).strip()[:12]
        when, _, message = git("log", "-1", "--format=%ct%x09%s", rev, cwd=repo).strip().partition("\t")
        snap = self.data / "snapshots" / team.slug / rev
        if not snap.exists():
            tmp = snap.with_name(rev + ".tmp")
            tmp.mkdir(parents=True, exist_ok=True)
            prefix = self.cfg.folder.strip("/")
            for g in self.cfg.games:
                name = f"{prefix}/{g}.py" if prefix else f"{g}.py"
                try:
                    (tmp / f"{g}.py").write_text(git("show", f"{rev}:{name}", cwd=repo), encoding="utf-8")
                except RuntimeError:
                    pass  # missing file: the check reports it
            tmp.rename(snap)
        return self._version(rev, float(when), message, snap)

    def _from_files(self, team: Team, files: dict[str, Path], what: str) -> Version:
        texts = {g: p.read_text(encoding="utf-8") for g, p in files.items() if p.is_file()}
        h = hashlib.sha1("\0".join(f"{g}\0{t}" for g, t in sorted(texts.items())).encode()).hexdigest()[:12]
        snap = self.data / "snapshots" / team.slug / h
        if not snap.exists():
            snap.mkdir(parents=True)
            for g, t in texts.items():
                (snap / f"{g}.py").write_text(t, encoding="utf-8")
        return self._version(h, time.time(), what, snap)

    def _version(self, rev: str, when: float, message: str, snap: Path) -> Version:
        for p in snap.glob("*.py"):
            p.chmod(0o644)
        reports = check.check_folder(snap, tuple(self.cfg.games))
        checks = {g: [e.replace(str(snap) + "/", "") for e in r.errors] for g, r in reports.items()}
        return Version(rev=rev, when=when, message=message[:120], folder=snap, checks=checks)
