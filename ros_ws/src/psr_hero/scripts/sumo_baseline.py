#!/usr/bin/env python3
"""Sumo baseline opponent: deliberately simple, meant to be beaten.

The robot turns towards the opponent and drives at it at a moderate speed,
weaving a little so that two baselines do not lock head-on forever. When its
own centre gets close to the edge of the ring it turns back to the centre.
It does not use the lidar, does not predict the opponent and has no strategy
for angles or timing.

Run:  ./run.sh launch sumo robot0:=template robot1:=baseline
"""
import math

import rospy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry

from psr_hero.utils import W_MAX, clamp, pose_from_odom, wrap_angle

RING_RADIUS = 0.40  # m
EDGE_MARGIN = 0.08  # m, head back to the centre when this close to the edge
SPEED = 0.12  # m/s, below the 0.20 m/s limit on purpose
K_W = 4.0
WEAVE = 0.35  # rad, amplitude of the side-to-side aim offset


class Sumo:
    def __init__(self):
        rospy.init_node("sumo_baseline")
        self.robot = rospy.get_param("~robot", 0)
        self.opponent = rospy.get_param("~opponent", 1)
        self.me = None
        self.opp = None
        self.pub = rospy.Publisher("/hero_%d/cmd_vel" % self.robot, Twist, queue_size=1)
        rospy.Subscriber("/hero_%d/odom" % self.robot, Odometry, self.on_me, queue_size=1)
        rospy.Subscriber("/hero_%d/odom" % self.opponent, Odometry, self.on_opp, queue_size=1)
        rospy.loginfo("sumo_baseline running on hero_%d", self.robot)

    def on_me(self, msg):
        self.me = pose_from_odom(msg)

    def on_opp(self, msg):
        self.opp = pose_from_odom(msg)

    def compute_command(self, me, opp, speed, now):
        """me, opp: (x, y, yaw). speed: own forward speed. now: time (s). Returns (v, w)."""
        x, y, yaw = me
        if math.hypot(x, y) > RING_RADIUS - EDGE_MARGIN:
            target = math.atan2(-y, -x)  # back to the centre
            weave = 0.0
        else:
            target = math.atan2(opp[1] - y, opp[0] - x)
            weave = WEAVE * math.sin(1.3 * now + 2.0 * self.robot)
        error = wrap_angle(target + weave - yaw)
        v = SPEED * max(0.0, math.cos(error))
        return v, clamp(K_W * error, -W_MAX, W_MAX)

    def run(self):
        rate = rospy.Rate(20)
        while not rospy.is_shutdown():
            if self.me is not None and self.opp is not None:
                v, w = self.compute_command(self.me, self.opp, 0.0, rospy.get_time())
                cmd = Twist()
                cmd.linear.x, cmd.angular.z = v, w
                self.pub.publish(cmd)
            rate.sleep()


if __name__ == "__main__":
    Sumo().run()
