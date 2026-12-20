"""Static checks of a controller file (the league runs them before every match; students run
them with ./run.sh check).

A controller is one Python file per game that the ROS container can run as it is: valid
Python 3.8 syntax (the Noetic interpreter), and imports limited to the standard library,
numpy, rospy, the ROS message packages and psr_hero. Modules that start processes, open
sockets or load native code are refused.

    python -m hero_league.check projeto-final/              sumo.py, ctf.py, soccer.py
    python -m hero_league.check my_sumo.py
    python -m hero_league.check projeto-final/ --games sumo
"""

from __future__ import annotations

import argparse
import ast
import sys
from dataclasses import dataclass, field
from pathlib import Path

GAMES = ("sumo", "ctf", "soccer")
MAX_BYTES = 5_000_000  # an exported policy with its weights fits easily

THIRD_PARTY = {"numpy", "rospy", "geometry_msgs", "nav_msgs", "sensor_msgs", "std_msgs", "psr_hero"}
FORBIDDEN = {"subprocess", "socket", "multiprocessing", "ctypes", "asyncio", "signal", "pty", "shutil"}
FORBIDDEN_CALLS = {("os", "system"), ("os", "popen"), ("os", "fork"), ("os", "kill"), ("os", "remove"),
                   ("os", "unlink"), ("os", "rmdir"), ("os", "execv"), ("os", "execvp"), ("os", "spawnl")}

# Used when the interpreter is older than 3.10 (no sys.stdlib_module_names).
_STDLIB_FALLBACK = {
    "__future__", "abc", "argparse", "array", "base64", "binascii", "bisect", "builtins", "cmath",
    "collections", "contextlib", "copy", "csv", "dataclasses", "datetime", "decimal", "enum",
    "fractions", "functools", "gzip", "hashlib", "heapq", "io", "itertools", "json", "logging",
    "lzma", "math", "operator", "os", "pickle", "queue", "random", "re", "statistics", "string",
    "struct", "sys", "threading", "time", "traceback", "types", "typing", "warnings", "zlib",
}


def stdlib_modules() -> set[str]:
    return set(getattr(sys, "stdlib_module_names", _STDLIB_FALLBACK))


@dataclass
class Report:
    path: str
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def check_source(source: str, path: str = "<file>") -> Report:
    """Check the text of one controller file."""
    rep = Report(path)
    if len(source.encode()) > MAX_BYTES:
        rep.errors.append(f"file larger than {MAX_BYTES // 1_000_000} MB")
        return rep
    try:
        tree = ast.parse(source, filename=path, feature_version=(3, 8))
    except SyntaxError as e:
        rep.errors.append(f"line {e.lineno}: syntax error (Python 3.8): {e.msg}")
        return rep
    allowed = stdlib_modules() | THIRD_PARTY
    for node in ast.walk(tree):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names = [node.module]
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("__import__", "exec", "eval"):
            rep.errors.append(f"line {node.lineno}: {node.func.id}() is not allowed")
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) \
                and (node.value.id, node.attr) in FORBIDDEN_CALLS:
            rep.errors.append(f"line {node.lineno}: {node.value.id}.{node.attr} is not allowed")
        for name in names:
            top = name.split(".")[0]
            if top in FORBIDDEN:
                rep.errors.append(f"line {node.lineno}: import of '{top}' is not allowed")
            elif top not in allowed:
                rep.errors.append(f"line {node.lineno}: '{top}' is not available in the ROS container "
                                  "(allowed: standard library, numpy, rospy, ROS messages, psr_hero)")
    return rep


def check_file(path: Path) -> Report:
    if not path.is_file():
        return Report(str(path), [f"missing file {path.name}"])
    try:
        source = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return Report(str(path), ["the file is not UTF-8 text"])
    return check_source(source, str(path))


def check_folder(folder: Path, games: tuple[str, ...] = GAMES) -> dict[str, Report]:
    """One report per game: <folder>/<game>.py."""
    return {g: check_file(folder / f"{g}.py") for g in games}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="./run.sh check", description="Check controller files against the league rules.")
    p.add_argument("path", type=Path, help="a folder with sumo.py, ctf.py, soccer.py, or one .py file")
    p.add_argument("--games", default=",".join(GAMES), help="games to check in a folder (default: sumo,ctf,soccer)")
    args = p.parse_args(argv)
    if args.path.is_dir():
        reports = list(check_folder(args.path, tuple(g for g in args.games.split(",") if g)).values())
    else:
        reports = [check_file(args.path)]
    for rep in reports:
        print(("ok    " if rep.ok else "FAIL  ") + rep.path)
        for e in rep.errors:
            print("      " + e)
    return 0 if all(r.ok for r in reports) else 1


if __name__ == "__main__":
    sys.exit(main())
