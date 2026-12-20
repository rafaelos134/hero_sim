#!/usr/bin/env python3
"""Adapt the topics of the real HeRo (verlab/hero_common) to the ones of the simulator.

Run it on the ROS master next to hero_bringup and the AprilTag localization; then start
the controller with run_file.py --real, which remaps the remaining names.

    real robot                                  simulator / your controller
    /hero_N/laser   16 values, pi/8 apart  ->   /hero_N/laser8  8 beams, pi/4 apart (the measured ones)
    /hero_N/pose    tags + wheel odometry       (remapped by run_file.py --real to /hero_N/odom)
    /hero_N/velocity_controller/cmd_vel         (remapped by run_file.py --real from /hero_N/cmd_vel)

The real scan starts at -pi with a step of pi/8, and only its even indices are measured
(the odd ones are interpolated by the firmware), so beam k of the simulator is index 2k.

    rosrun psr_hero hero_real_adapter.py _robots:="[0, 1]"
"""
import math

import rospy
from sensor_msgs.msg import LaserScan

from psr_hero.utils import LIDAR_BEAMS, LIDAR_FIRST_ANGLE, LIDAR_RANGE_MAX, LIDAR_STEP


def to_sim(msg):
    """The 8 measured beams of a 16-value real scan, in the simulator's order and limits."""
    out = LaserScan()
    out.header = msg.header
    out.angle_min = LIDAR_FIRST_ANGLE
    out.angle_increment = LIDAR_STEP
    out.angle_max = LIDAR_FIRST_ANGLE + (LIDAR_BEAMS - 1) * LIDAR_STEP
    out.range_min = msg.range_min
    out.range_max = LIDAR_RANGE_MAX
    step = max(1, int(round(LIDAR_STEP / msg.angle_increment))) if msg.angle_increment > 0 else 2
    ranges = list(msg.ranges)[::step][:LIDAR_BEAMS]
    out.ranges = [LIDAR_RANGE_MAX if (r != r or math.isinf(r) or r > LIDAR_RANGE_MAX) else r for r in ranges]
    return out


def main():
    rospy.init_node("hero_real_adapter")
    robots = rospy.get_param("~robots", [0])
    pubs = {}
    for i in robots:
        pubs[i] = rospy.Publisher("/hero_%d/laser8" % i, LaserScan, queue_size=1)
        rospy.Subscriber("/hero_%d/laser" % i, LaserScan, lambda m, i=i: pubs[i].publish(to_sim(m)), queue_size=1)
    rospy.loginfo("hero_real_adapter: robots %s (/hero_N/laser -> /hero_N/laser8)", robots)
    rospy.spin()


if __name__ == "__main__":
    main()
