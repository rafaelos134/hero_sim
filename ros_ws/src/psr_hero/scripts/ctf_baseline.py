#!/usr/bin/env python3
"""Capture-the-flag baseline: deliberately simple, meant to be beaten.

One node per robot, with the same parameters as ctf_template.py
(~robot, ~team, ~role, ~opponents).

  attacker  drives straight to the enemy flag and straight back home with it;
            it never dodges the defenders
  defender  waits a little in front of its own flag; when an opponent enters
            its half close to the flag, it chases that opponent

Both roles move below the robot's speed limit.

Run:  ./run.sh launch ctf blue:=template red:=baseline
"""
import math

import rospy
from geometry_msgs.msg import PointStamped, Twist
from nav_msgs.msg import Odometry
from std_msgs.msg import Bool

from psr_hero.utils import W_MAX, clamp, pose_from_odom, wrap_angle

BASE_X = 0.62  # m, blue at -BASE_X, red at +BASE_X
ATTACK_SPEED = 0.13  # m/s
DEFEND_SPEED = 0.10  # m/s
GUARD_DISTANCE = 0.18  # m in front of the own flag, towards the centre line
CHASE_RANGE = 0.40  # m, intruders this close to the own flag are chased
K_W = 4.0


def go_to(me, target, speed):
    """Turn towards a point and drive to it. Returns (v, w)."""
    dx, dy = target[0] - me[0], target[1] - me[1]
    error = wrap_angle(math.atan2(dy, dx) - me[2])
    v = min(speed, 1.5 * math.hypot(dx, dy)) * max(0.0, math.cos(error))
    return v, clamp(K_W * error, -W_MAX, W_MAX)


class CaptureTheFlag:
    def __init__(self):
        rospy.init_node("ctf_baseline")
        self.robot = rospy.get_param("~robot", 0)
        self.team = rospy.get_param("~team", "blue" if self.robot == 0 else "red")
        self.role = rospy.get_param("~role", "attacker")
        self.opponents = list(rospy.get_param("~opponents", [1 if self.robot == 0 else 0]))
        self.blue = self.team == "blue"
        self.home = (-BASE_X if self.blue else BASE_X, 0.0)
        self.me = None
        self.opp = {}
        self.enemy_flag = None
        self.own_flag = None
        self.carrying = False
        self.pub = rospy.Publisher("/hero_%d/cmd_vel" % self.robot, Twist, queue_size=1)
        enemy, own = ("red", "blue") if self.blue else ("blue", "red")
        rospy.Subscriber("/hero_%d/odom" % self.robot, Odometry, self.on_me, queue_size=1)
        for k in self.opponents:
            rospy.Subscriber("/hero_%d/odom" % k, Odometry, self.on_opp, k, queue_size=1)
        rospy.Subscriber("/flag/" + enemy, PointStamped, self.on_enemy_flag, queue_size=1)
        rospy.Subscriber("/flag/" + own, PointStamped, self.on_own_flag, queue_size=1)
        rospy.Subscriber("/hero_%d/has_flag" % self.robot, Bool, self.on_has_flag, queue_size=1)
        rospy.loginfo("ctf_baseline running on hero_%d (%s %s)", self.robot, self.team, self.role)

    def on_me(self, msg):
        self.me = pose_from_odom(msg)

    def on_opp(self, msg, k):
        self.opp[k] = pose_from_odom(msg)

    def on_enemy_flag(self, msg):
        self.enemy_flag = (msg.point.x, msg.point.y)

    def on_own_flag(self, msg):
        self.own_flag = (msg.point.x, msg.point.y)

    def on_has_flag(self, msg):
        self.carrying = msg.data

    def in_own_half(self, x):
        return x < 0.0 if self.blue else x > 0.0

    def compute_command(self, me, opponents, enemy_flag, own_flag, carrying):
        """me: (x, y, yaw). opponents: list of (x, y, yaw). flags: (x, y). Returns (v, w)."""
        if self.role == "attacker":
            return go_to(me, self.home if carrying else enemy_flag, ATTACK_SPEED)
        intruders = [o for o in opponents if self.in_own_half(o[0])
                     and math.hypot(o[0] - self.home[0], o[1] - self.home[1]) < CHASE_RANGE]
        if intruders:
            target = min(intruders, key=lambda o: math.hypot(o[0] - me[0], o[1] - me[1]))
            return go_to(me, target, DEFEND_SPEED)
        toward_centre = 1.0 if self.blue else -1.0
        return go_to(me, (self.home[0] + toward_centre * GUARD_DISTANCE, 0.0), DEFEND_SPEED)

    def run(self):
        rate = rospy.Rate(20)
        while not rospy.is_shutdown():
            ready = (self.me is not None and len(self.opp) == len(self.opponents)
                     and self.enemy_flag is not None and self.own_flag is not None)
            if ready:
                v, w = self.compute_command(self.me, list(self.opp.values()), self.enemy_flag,
                                            self.own_flag, self.carrying)
                cmd = Twist()
                cmd.linear.x, cmd.angular.z = v, w
                self.pub.publish(cmd)
            rate.sleep()


if __name__ == "__main__":
    CaptureTheFlag().run()
