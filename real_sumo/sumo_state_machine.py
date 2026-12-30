#!/usr/bin/env python3
"""Sumo with a simple finite-state machine (a hero_sim kit node; same interface as sumo_template.py).

The same file runs in the simulator and on the real HeRo, unchanged:
    simulator:  copy it to kit/exercises/sumo/ and   ./run.sh run sumo robot0:=sumo_state_machine.py robot1:=none
    real robot: real_sumo/run_sumo_real.sh real_sumo/sumo_state_machine.py

States
    ALIGN   turn in place towards the opponent                      -> ATTACK when aligned
    ATTACK  drive at the opponent, aiming a little behind it on the
            line from the ring centre (pushes it towards the edge); -> ALIGN if it gets off to the side
            in contact, aim at its centre and keep pushing           (never ALIGN while in contact)
    RECOVER own centre close to the edge: turn to the centre and
            drive back in                                           -> ALIGN once well inside
RECOVER has priority: it is entered from any state when the robot is near the edge.

Parameters: ~robot, ~opponent, ~v_attack (default V_ATTACK), ~v_recover (default V_RECOVER).
Topics: /hero_N/odom (own and opponent pose, ring frame, centre (0, 0)), /hero_N/cmd_vel (output),
/hero_N/sumo_state (std_msgs/String, the current state, for logging).
"""
import math

import rospy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from std_msgs.msg import String

from psr_hero.utils import W_MAX, clamp, pose_from_odom, wrap_angle

RING_RADIUS = 0.40   # m
EDGE = 0.30          # m: enter RECOVER when the own centre is farther than this from the ring centre
SAFE = 0.20          # m: leave RECOVER inside this radius
ALIGNED = 0.25       # rad: heading error to start the attack
LOST_AIM = 0.70      # rad: heading error that sends ATTACK back to ALIGN
V_ATTACK = 0.15      # m/s
V_RECOVER = 0.08     # m/s
K_W = 3.0            # rad/s per rad
BEHIND = 0.05        # m: aim this far behind the opponent, on the line from the centre through it
CONTACT = 0.10       # m between centres: in contact (two HeRo radii are ~0.075 m)


class SumoFSM:
    def __init__(self):
        rospy.init_node("sumo_state_machine")
        self.robot = rospy.get_param("~robot", 0)
        self.opponent = rospy.get_param("~opponent", 1)
        self.me = None
        self.opp = None
        self.state = "ALIGN"
        self.v_attack = float(rospy.get_param("~v_attack", V_ATTACK))    # m/s
        self.v_recover = float(rospy.get_param("~v_recover", V_RECOVER))  # m/s
        self.pub = rospy.Publisher("/hero_%d/cmd_vel" % self.robot, Twist, queue_size=1)
        self.pub_state = rospy.Publisher("/hero_%d/sumo_state" % self.robot, String, queue_size=1, latch=True)
        rospy.Subscriber("/hero_%d/odom" % self.robot, Odometry, self.on_me, queue_size=1)
        rospy.Subscriber("/hero_%d/odom" % self.opponent, Odometry, self.on_opp, queue_size=1)
        self.pub_state.publish(String(self.state))

    def on_me(self, msg):
        self.me = pose_from_odom(msg)

    def on_opp(self, msg):
        self.opp = pose_from_odom(msg)

    def goto(self, s):
        if s != self.state:
            rospy.loginfo("sumo_fsm: %s -> %s", self.state, s)
            self.state = s
            self.pub_state.publish(String(s))

    def step(self, me, opp):
        """One FSM step: update the state, return (v, w)."""
        x, y, yaw = me
        ox, oy, _ = opp
        r = math.hypot(x, y)

        # transitions
        if r > EDGE:
            self.goto("RECOVER")
        if self.state == "RECOVER" and r < SAFE:
            self.goto("ALIGN")
        ro = math.hypot(ox, oy)
        ux, uy = (ox / ro, oy / ro) if ro > 1e-3 else (1.0, 0.0)
        contact = math.hypot(ox - x, oy - y) < CONTACT
        if contact:
            tx, ty = ox, oy  # pushing: aim at its centre
        else:
            tx, ty = ox + BEHIND * ux, oy + BEHIND * uy  # a point just behind the opponent, seen from the centre
        err = wrap_angle(math.atan2(ty - y, tx - x) - yaw)
        if self.state == "ALIGN" and (abs(err) < ALIGNED or (contact and abs(err) < LOST_AIM)):
            self.goto("ATTACK")
        elif self.state == "ATTACK" and abs(err) > LOST_AIM and not contact:
            self.goto("ALIGN")

        # actions
        if self.state == "RECOVER":
            e = wrap_angle(math.atan2(-y, -x) - yaw)
            return self.v_recover * max(0.0, math.cos(e)), clamp(K_W * e, -W_MAX, W_MAX)
        if self.state == "ALIGN":
            return 0.0, clamp(K_W * err, -W_MAX, W_MAX)
        return self.v_attack * max(0.0, math.cos(err)), clamp(K_W * err, -W_MAX, W_MAX)  # ATTACK

    def run(self):
        rate = rospy.Rate(20)
        while not rospy.is_shutdown():
            if self.me is not None and self.opp is not None:
                v, w = self.step(self.me, self.opp)
                cmd = Twist()
                cmd.linear.x, cmd.angular.z = v, w
                self.pub.publish(cmd)
            rate.sleep()


if __name__ == "__main__":
    SumoFSM().run()
