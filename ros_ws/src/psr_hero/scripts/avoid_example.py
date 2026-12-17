#!/usr/bin/env python3
"""Obstacle avoidance with the 8-beam lidar (working example).

The robot cruises forward. Each beam that sees something closer than D_SAFE
votes to turn away from it, and the forward speed drops as the front beam
closes in. A head-on obstacle is symmetric, so the robot picks a side and
keeps it until the front is clear again.
"""
import math

import rospy
from geometry_msgs.msg import Twist
from sensor_msgs.msg import LaserScan

from psr_hero.utils import W_MAX, beam_angle, clamp

CRUISE = 0.12  # m/s
D_SAFE = 0.28  # m, beams closer than this start to push the robot away
D_BLOCKED = 0.08  # m, a beam this close counts as fully blocked
K_TURN = 3.0  # rad/s per unit of danger


class Avoid:
    def __init__(self):
        rospy.init_node("avoid_example")
        self.robot = rospy.get_param("~robot", 0)
        self.side = 0  # +1 turn left, -1 turn right, 0 free
        self.pub = rospy.Publisher("/hero_%d/cmd_vel" % self.robot, Twist, queue_size=1)
        rospy.Subscriber("/hero_%d/laser" % self.robot, LaserScan, self.on_scan, queue_size=1)
        rospy.loginfo("avoid_example running on hero_%d", self.robot)

    def compute_command(self, ranges):
        """ranges: 8 distances (m). Returns (linear_x, angular_z)."""
        danger = [clamp((D_SAFE - r) / (D_SAFE - D_BLOCKED), 0.0, 1.0) for r in ranges]
        left = right = 0.0
        for k, d in enumerate(danger):
            a = beam_angle(k)
            weight = max(0.0, math.cos(a))  # front beams matter more than side beams
            if a > 0:
                left += weight * d
            elif a < 0:
                right += weight * d
        front = danger[4]

        w = K_TURN * (right - left)  # obstacle on the left: turn right (negative)
        if front > 0.05:
            if self.side == 0:  # head-on: choose the freer side once
                self.side = 1 if left <= right else -1
            w += self.side * K_TURN * front
        else:
            self.side = 0
        v = CRUISE * (1.0 - front)
        return v, clamp(w, -W_MAX, W_MAX)

    def on_scan(self, scan):
        v, w = self.compute_command(list(scan.ranges))
        cmd = Twist()
        cmd.linear.x, cmd.angular.z = v, w
        self.pub.publish(cmd)


if __name__ == "__main__":
    Avoid()
    rospy.spin()
