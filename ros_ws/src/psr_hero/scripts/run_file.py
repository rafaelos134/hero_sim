#!/usr/bin/env python3
"""Run a controller file that is not part of this package.

roslaunch can only start the scripts of a package. The launch files use this node when
an argument names a file (anything ending in .py): it runs that file as if it had been
started directly, so the file keeps the node name and the private parameters (robot,
opponent, team, role) that the launch file sets.

    rosrun psr_hero run_file.py /path/to/my_sumo.py _robot:=0 _opponent:=1

With --real the file drives real HeRo robots (verlab/hero_common) instead: the topics of
the simulator are remapped to the robot's (see docs/real-robot.md and hero_real_adapter.py).

    rosrun psr_hero run_file.py --real my_sumo.py _robot:=0 _opponent:=1
"""
import os
import runpy
import sys

MAX_ROBOTS = 8  # remapping the names of robots that do not exist is harmless


def real_remaps():
    """Simulator topic names -> real HeRo names, for every robot id."""
    out = []
    for i in range(MAX_ROBOTS):
        out += ["/hero_%d/cmd_vel:=/hero_%d/velocity_controller/cmd_vel" % (i, i),
                "/hero_%d/odom:=/hero_%d/pose" % (i, i),  # arena pose: AprilTags + wheel odometry (EKF)
                "/hero_%d/laser:=/hero_%d/laser8" % (i, i)]  # 8 beams, from hero_real_adapter.py
    return out


def main():
    real = "--real" in sys.argv[1:]
    sys.argv = [a for a in sys.argv if a != "--real"]
    files = [a for a in sys.argv[1:] if a.endswith(".py") and ":=" not in a]
    if not files:
        sys.exit("usage: run_file.py <controller.py> [ros args]")
    path = os.path.abspath(files[0])
    if not os.path.isfile(path):
        sys.exit("run_file.py: no such file: %s" % path)
    # the controller sees the ROS arguments (__name:=, _robot:=, ...) but not its own path
    sys.argv = [path] + [a for a in sys.argv[1:] if a != files[0]] + (real_remaps() if real else [])
    sys.path.insert(0, os.path.dirname(path))  # helpers next to the file can be imported
    runpy.run_path(path, run_name="__main__")


if __name__ == "__main__":
    main()
