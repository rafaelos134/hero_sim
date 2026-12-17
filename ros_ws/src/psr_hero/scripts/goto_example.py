#!/usr/bin/env python3
"""Go-to-goal with a proportional controller (working example).

The goal arrives on /hero_N/goal and the pose on /hero_N/odom. The robot turns
towards the goal and drives forward more slowly as the heading error grows.
"""
import math

import rospy
from geometry_msgs.msg import PointStamped, Twist
from nav_msgs.msg import Odometry

from psr_hero.utils import W_MAX, clamp, pose_from_odom, wrap_angle

K_V = 0.8  # 1/s, linear speed per metre of distance
K_W = 3.0  # 1/s, angular speed per radian of heading error
V_CRUISE = 0.15  # m/s


class Goto:
    def __init__(self):
        rospy.init_node("goto_example")
        self.robot = rospy.get_param("~robot", 0)
        self.pose = None
        self.goal = None
        self.pub = rospy.Publisher("/hero_%d/cmd_vel" % self.robot, Twist, queue_size=1)
        rospy.Subscriber("/hero_%d/odom" % self.robot, Odometry, self.on_odom, queue_size=1)
        rospy.Subscriber("/hero_%d/goal" % self.robot, PointStamped, self.on_goal, queue_size=1)
        rospy.loginfo("goto_example running on hero_%d", self.robot)

    def compute_command(self, pose, goal):
        """pose: (x, y, yaw). goal: (x, y). Returns (linear_x, angular_z)."""
        x, y, yaw = pose
        dx, dy = goal[0] - x, goal[1] - y
        distance = math.hypot(dx, dy)
        error = wrap_angle(math.atan2(dy, dx) - yaw)
        v = clamp(K_V * distance, 0.0, V_CRUISE) * max(0.0, math.cos(error))
        w = clamp(K_W * error, -W_MAX, W_MAX)
        return v, w

    def on_odom(self, msg):
        self.pose = pose_from_odom(msg)
        if self.goal is None:
            return
        v, w = self.compute_command(self.pose, self.goal)
        cmd = Twist()
        cmd.linear.x, cmd.angular.z = v, w
        self.pub.publish(cmd)

    def on_goal(self, msg):
        self.goal = (msg.point.x, msg.point.y)


if __name__ == "__main__":
    Goto()
    rospy.spin()
