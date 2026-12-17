#!/usr/bin/env python3
"""Soccer baseline team: deliberately simple, meant to be beaten.

One node drives the three robots of a team (`_team:=blue` attacks +x,
`_team:=red` attacks -x) with fixed roles and no coordination:

  keeper    slides along its goal line, following the ball's y
  striker   goes to a point behind the ball (around it if needed) and then
            drives through it
  defender  waits in its own half on the ball's y

Speeds are kept below the robot's limit. There is no passing, no obstacle
avoidance and no prediction of the ball.

Run:  ./run.sh launch soccer blue:=template red:=baseline
"""
import math

import rospy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry

from psr_hero.utils import W_MAX, clamp, pose_from_odom, wrap_angle

FIELD_L, FIELD_W = 1.8, 1.2
GOAL_W = 0.40
SPEED = 0.14  # m/s
K_W = 4.0
BEHIND = 0.08  # m, the striker lines up this far behind the ball
TEAMS = {"blue": (0, +1), "red": (3, -1)}  # first robot id, attack direction on x


def go_to(me, target, speed=SPEED):
    """Turn towards a point and drive to it. Returns (v, w)."""
    dx, dy = target[0] - me[0], target[1] - me[1]
    error = wrap_angle(math.atan2(dy, dx) - me[2])
    v = min(speed, 1.5 * math.hypot(dx, dy)) * max(0.0, math.cos(error))
    return v, clamp(K_W * error, -W_MAX, W_MAX)


class Soccer:
    def __init__(self):
        rospy.init_node("soccer_baseline")
        team = rospy.get_param("~team", "blue")
        self.first, self.attack = TEAMS[team]
        self.ids = [self.first + k for k in range(3)]
        self.poses = {}
        self.ball = None
        self.pubs = {i: rospy.Publisher("/hero_%d/cmd_vel" % i, Twist, queue_size=1) for i in self.ids}
        for i in range(6):
            rospy.Subscriber("/hero_%d/odom" % i, Odometry, self.on_odom, i, queue_size=1)
        rospy.Subscriber("/ball/odom", Odometry, self.on_ball, queue_size=1)
        rospy.loginfo("soccer_baseline running for team %s", team)

    def on_odom(self, msg, i):
        self.poses[i] = pose_from_odom(msg)

    def on_ball(self, msg):
        self.ball = (msg.pose.pose.position.x, msg.pose.pose.position.y)

    def compute_commands(self, poses, ball):
        """poses: id -> (x, y, yaw) for the six robots. ball: (x, y). Returns three (v, w)."""
        a = self.attack
        bx, by = ball
        keeper, striker, defender = (poses[i] for i in self.ids)

        own_goal_x = -a * (FIELD_L / 2 - 0.06)
        keep = go_to(keeper, (own_goal_x, clamp(by, -GOAL_W / 2, GOAL_W / 2)))

        if (bx - striker[0]) * a < 0.0:  # on the wrong side of the ball: go around it
            side = 1.0 if striker[1] >= by else -1.0
            target = (bx - a * BEHIND, by + side * 2 * BEHIND)
        elif abs(by - striker[1]) < 0.05:  # lined up behind the ball: drive through it, slightly
            target = (bx + a * 0.1, by + 0.03)  # off-centre so that two strikers do not lock the ball
        else:
            target = (bx - a * BEHIND, by)
        strike = go_to(striker, target)

        guard = go_to(defender, (-a * FIELD_L / 4, clamp(by, -FIELD_W / 3, FIELD_W / 3)))
        return [keep, strike, guard]

    def run(self):
        rate = rospy.Rate(20)
        while not rospy.is_shutdown():
            if self.ball is not None and len(self.poses) == 6:
                for i, (v, w) in zip(self.ids, self.compute_commands(self.poses, self.ball)):
                    cmd = Twist()
                    cmd.linear.x, cmd.angular.z = v, w
                    self.pubs[i].publish(cmd)
            rate.sleep()


if __name__ == "__main__":
    Soccer().run()
