"""Every node type that a launch file can name exists and is executable."""
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parents[1] / "ros_ws" / "src" / "psr_hero"
KIT = Path(__file__).resolve().parents[1] / "kit" / "exercises" / "launch"

# launch file -> values each selector argument may take
CHOICES = {
    "avoid.launch": {"mode": ["example", "template"]},
    "goto.launch": {"mode": ["example", "template"]},
    "sumo.launch": {"robot0": ["baseline", "template"], "robot1": ["baseline", "template"]},
    "soccer.launch": {"blue": ["baseline", "template"], "red": ["baseline", "template"]},
    "ctf.launch": {"blue": ["baseline", "template"], "red": ["baseline", "template"]},
}


@pytest.mark.parametrize("launch", sorted(CHOICES))
def test_node_types_exist(launch):
    root = ET.parse(PKG / "launch" / launch).getroot()
    defaults = {a.get("name"): a.get("default") for a in root.iter("arg")}
    for name, values in CHOICES[launch].items():
        assert defaults[name] in values, f"default of {name} in {launch}"
    for node in root.iter("node"):
        if node.get("pkg") != "psr_hero":
            continue
        typ = node.get("type")
        # type="$(eval 'run_file.py' if arg('A').endswith('.py') else 'prefix_' + arg('A') + '.py')"
        m = re.search(r"else '(\w+_)' \+ arg\('(\w+)'\) \+ '\.py'", typ)
        scripts = [m.group(1) + value + ".py" for value in CHOICES[launch][m.group(2)]] if m else [typ]
        if m:
            scripts.append("run_file.py")
            assert f"arg('{m.group(2)}')" in node.get("args", ""), f"{launch}: run_file.py needs the file in args"
        for script in scripts:
            path = PKG / "scripts" / script
            assert path.exists(), f"{launch} names {script}"
            assert os.access(path, os.X_OK), f"{script} is not executable"


def test_bridge_launch_defaults():
    root = ET.parse(PKG / "launch" / "bridge.launch").getroot()
    defaults = {a.get("name"): a.get("default") for a in root.iter("arg")}
    assert defaults["noise"] == "$(optenv PSR_NOISE 1)"


@pytest.mark.parametrize("launch", sorted(p.name for p in KIT.glob("*.launch")))
def test_kit_launch_files_use_the_kit_package(launch):
    root = ET.parse(KIT / launch).getroot()
    pkgs = {n.get("pkg") for n in root.iter("node")}
    assert pkgs == {"psr_exercises"}
