"""Pytest setup: import paths for the simulator and the ROS package, and ROS stubs.

The unit tests need neither Genesis nor ROS: the scenarios, the lidar geometry and
the noise model are plain Python, and the controller scripts are loaded with the
ROS modules replaced by mocks (only their pure compute_command methods are used).
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "ros_ws" / "src" / "psr_hero" / "scripts"
sys.path.insert(0, str(ROOT / "sim"))
sys.path.insert(0, str(ROOT / "ros_ws" / "src" / "psr_hero" / "src"))

ROS_MODULES = ("rospy", "geometry_msgs", "geometry_msgs.msg", "nav_msgs", "nav_msgs.msg",
               "sensor_msgs", "sensor_msgs.msg", "std_msgs", "std_msgs.msg")


@pytest.fixture
def load_node(monkeypatch):
    """load_node(script, **params) -> the node object of ros_ws/.../scripts/<script>.py."""
    for name in ROS_MODULES:
        monkeypatch.setitem(sys.modules, name, MagicMock())

    def load(script: str, **params):
        sys.modules["rospy"].get_param = lambda key, default=None: params.get(key.lstrip("~"), default)
        spec = importlib.util.spec_from_file_location(script, SCRIPTS / f"{script}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        classes = [c for c in vars(module).values() if isinstance(c, type) and c.__module__ == script]
        assert len(classes) == 1, f"{script} should define one node class"
        return classes[0]()

    return load
