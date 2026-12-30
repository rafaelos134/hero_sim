#!/usr/bin/env python3
"""Push test (a hero_sim kit node): drive straight ahead at the kit's maximum speed, no steering.

Used on the real HeRo to check whether it can push a passive opponent at all. ~speed overrides the speed.
    real_sumo/run_sumo_real.sh real_sumo/sumo_push.py _opp_tag:=4 _v_max:=0.20 _round_time:=4
"""
import rospy
from geometry_msgs.msg import Twist

from psr_hero.utils import V_MAX


def main():
    rospy.init_node("sumo_push")
    robot = rospy.get_param("~robot", 0)
    speed = float(rospy.get_param("~speed", V_MAX))  # m/s; the kit's V_MAX by default
    pub = rospy.Publisher("/hero_%d/cmd_vel" % robot, Twist, queue_size=1)
    rate = rospy.Rate(20)
    cmd = Twist()
    cmd.linear.x = speed
    while not rospy.is_shutdown():
        pub.publish(cmd)
        rate.sleep()


if __name__ == "__main__":
    main()
