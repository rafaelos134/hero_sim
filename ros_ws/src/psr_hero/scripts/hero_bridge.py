#!/usr/bin/env python3
"""Bridge between the Genesis simulator (TCP, JSON lines) and ROS 1.

Publishes, for every robot N:
  /hero_N/odom   nav_msgs/Odometry      pose in the 'world' frame, with sensor noise
  /hero_N/laser  sensor_msgs/LaserScan  8 beams, range 0.037 .. 0.5 m, with sensor noise
  /hero_N/goal   geometry_msgs/PointStamped   (go-to-goal scenario only)
and, when the scenario has them:
  /ball/odom     nav_msgs/Odometry      the puck (soccer)
  /game/state    std_msgs/String        JSON with the score / round information
  /flag/blue, /flag/red   geometry_msgs/PointStamped   current flag positions (ctf)
  /hero_N/has_flag        std_msgs/Bool                 robot N carries the enemy flag (ctf)

Sensor noise (default on; ~noise:=false or PSR_NOISE=0 gives the exact values, see psr_hero.noise):
  zero-mean Gaussian noise whose standard deviation changes slowly over time, independently
  for each robot and sensor (a mean-reverting random walk between a minimum and a maximum).
  odom position: sigma 1 .. 5 cm per axis (errors up to 15 cm); yaw: sigma 1 .. 5 deg;
  odom twist: sigma 0.5 .. 2 cm/s and 0.02 .. 0.1 rad/s; laser: sigma 2 .. 8 mm (beams that
  hit nothing keep reporting range_max); /ball/odom and /flag/* positions: sigma 0.5 .. 2 cm.
  The current variances are published in the pose and twist covariance of each Odometry.

Subscribes to /hero_N/cmd_vel (and /hero_N/velocity_controller/cmd_vel, the
topic used by the real robot) and /hero_N/led.
"""
import json
import math
import socket
import threading
import time

import rospy
from geometry_msgs.msg import PointStamped, Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, ColorRGBA, String

from psr_hero.noise import SensorNoise, noisy_range
from psr_hero.utils import LIDAR_BEAMS, LIDAR_FIRST_ANGLE, LIDAR_RANGE_MAX, LIDAR_RANGE_MIN, LIDAR_STEP


def quaternion_z(yaw):
    return 0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0)


def wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


class Bridge:
    def __init__(self):
        self.host = rospy.get_param("~host", "sim")
        self.port = int(rospy.get_param("~port", 11312))
        self.sock = None
        self.send_lock = threading.Lock()
        self.pubs = {}
        self.ball_pub = rospy.Publisher("/ball/odom", Odometry, queue_size=1)
        self.game_pub = rospy.Publisher("/game/state", String, queue_size=1)
        self.flag_pubs = {}
        self.has_flag_pubs = {}
        self.n = 0
        self.count = 0
        seed = rospy.get_param("~noise_seed", None)
        self.noise = SensorNoise(bool(rospy.get_param("~noise", True)), seed)
        rospy.loginfo("sensor noise %s", "on" if self.noise.enabled else "off")

    # --- ROS -> simulator ------------------------------------------------------

    def send(self, msg):
        with self.send_lock:
            if self.sock is None:
                return
            try:
                self.sock.sendall((json.dumps(msg) + "\n").encode())
            except OSError:
                pass

    def on_cmd(self, msg, i):
        self.send({"type": "cmd_vel", "id": i, "lin": msg.linear.x, "ang": msg.angular.z})

    def on_led(self, msg, i):
        self.send({"type": "led", "id": i, "r": msg.r, "g": msg.g, "b": msg.b})

    def setup_robots(self, layout):
        self.n = len(layout["colors"])
        for i in range(self.n):
            ns = "/hero_%d" % i
            self.pubs[i] = {
                "odom": rospy.Publisher(ns + "/odom", Odometry, queue_size=1),
                "laser": rospy.Publisher(ns + "/laser", LaserScan, queue_size=1),
                "goal": rospy.Publisher(ns + "/goal", PointStamped, queue_size=1),
            }
            rospy.Subscriber(ns + "/cmd_vel", Twist, self.on_cmd, i, queue_size=1)
            rospy.Subscriber(ns + "/velocity_controller/cmd_vel", Twist, self.on_cmd, i, queue_size=1)
            rospy.Subscriber(ns + "/led", ColorRGBA, self.on_led, i, queue_size=1)
        rospy.loginfo("scenario '%s' with %d robot(s)", layout["scenario"], self.n)

    # --- simulator -> ROS ------------------------------------------------------

    def publish_state(self, st):
        self.count += 1
        if self.count % 2:  # 50 Hz from the simulator, 25 Hz on the topics
            return
        stamp = rospy.Time.now()
        t = st["t"]
        nz = self.noise
        for r in st["robots"]:
            i = r["id"]
            if i not in self.pubs:
                continue
            ex, sx = nz(("x", i), "xy", t)
            ey, sy = nz(("y", i), "xy", t)
            eyaw, syaw = nz(("yaw", i), "yaw", t)
            ev, sv = nz(("v", i), "v", t)
            ew, sw = nz(("w", i), "w", t)
            odom = self.odom(stamp, r["x"] + ex, r["y"] + ey, wrap(r["yaw"] + eyaw), r["v"] + ev, r["w"] + ew,
                             "hero_%d/base_link" % i)
            self.covariance(odom, sx, sy, syaw, sv, sw)
            self.pubs[i]["odom"].publish(odom)

            scan = LaserScan()
            scan.header.stamp = stamp
            scan.header.frame_id = "hero_%d/laser_link" % i
            scan.angle_min = LIDAR_FIRST_ANGLE
            scan.angle_increment = LIDAR_STEP
            scan.angle_max = LIDAR_FIRST_ANGLE + (LIDAR_BEAMS - 1) * LIDAR_STEP
            scan.time_increment = 0.0
            scan.scan_time = 0.04
            scan.range_min = LIDAR_RANGE_MIN
            scan.range_max = LIDAR_RANGE_MAX
            ranges = []
            for k, d in enumerate(r["ranges"]):
                e, _ = nz(("laser", i, k), "laser", t)
                ranges.append(noisy_range(d, e, LIDAR_RANGE_MIN, LIDAR_RANGE_MAX))
            scan.ranges = ranges
            self.pubs[i]["laser"].publish(scan)

        for i, g in enumerate(st.get("goals", [])):
            if g is not None and i in self.pubs:
                msg = PointStamped()
                msg.header.stamp = stamp
                msg.header.frame_id = "world"
                msg.point.x, msg.point.y = g
                self.pubs[i]["goal"].publish(msg)

        puck = st.get("puck")
        if puck:
            ex, sx = nz("ball_x", "ball", t)
            ey, sy = nz("ball_y", "ball", t)
            evx, svx = nz("ball_vx", "ball_v", t)
            evy, svy = nz("ball_vy", "ball_v", t)
            vx, vy = puck["vx"] + evx, puck["vy"] + evy
            odom = self.odom(stamp, puck["x"] + ex, puck["y"] + ey, 0.0, 0.0, 0.0, "ball")
            odom.twist.twist.linear.x, odom.twist.twist.linear.y = vx, vy  # world frame
            self.covariance(odom, sx, sy, 0.0, svx, 0.0, svy)
            self.ball_pub.publish(odom)

        for m in st.get("markers", []):
            if m.get("kind") == "flag":
                if m["team"] not in self.flag_pubs:
                    self.flag_pubs[m["team"]] = rospy.Publisher("/flag/" + m["team"], PointStamped, queue_size=1)
                msg = PointStamped()
                msg.header.stamp = stamp
                msg.header.frame_id = "world"
                # a carried flag follows its carrier: same noise as the ball, so it does not leak the
                # carrier's true position
                ex, _ = nz("flag_%s_x" % m["team"], "ball", t)
                ey, _ = nz("flag_%s_y" % m["team"], "ball", t)
                msg.point.x, msg.point.y = m["x"] + ex, m["y"] + ey
                self.flag_pubs[m["team"]].publish(msg)

        for i, carrying in enumerate(st.get("game", {}).get("carrying", [])):
            if i not in self.has_flag_pubs:
                self.has_flag_pubs[i] = rospy.Publisher("/hero_%d/has_flag" % i, Bool, queue_size=1)
            self.has_flag_pubs[i].publish(Bool(data=bool(carrying)))

        game = dict(st.get("game", {}))
        game["t"] = round(st["t"], 2)
        game["message"] = st.get("message", "")
        self.game_pub.publish(String(data=json.dumps(game)))

    @staticmethod
    def covariance(msg, sx, sy, syaw, sv, sw, svy=0.0):
        """Current noise variances on the diagonals (x, y, yaw / vx, vy, wz)."""
        pc = [0.0] * 36
        pc[0], pc[7], pc[35] = sx * sx, sy * sy, syaw * syaw
        tc = [0.0] * 36
        tc[0], tc[7], tc[35] = sv * sv, svy * svy, sw * sw
        msg.pose.covariance = pc
        msg.twist.covariance = tc

    @staticmethod
    def odom(stamp, x, y, yaw, v, w, child):
        msg = Odometry()
        msg.header.stamp = stamp
        msg.header.frame_id = "world"
        msg.child_frame_id = child
        msg.pose.pose.position.x = x
        msg.pose.pose.position.y = y
        q = quaternion_z(yaw)
        msg.pose.pose.orientation.x, msg.pose.pose.orientation.y = q[0], q[1]
        msg.pose.pose.orientation.z, msg.pose.pose.orientation.w = q[2], q[3]
        msg.twist.twist.linear.x = v
        msg.twist.twist.angular.z = w
        return msg

    # --- connection loop -------------------------------------------------------

    def run(self):
        while not rospy.is_shutdown():
            try:
                sock = socket.create_connection((self.host, self.port), timeout=3.0)
            except OSError as err:
                rospy.logwarn_throttle(5.0, "waiting for the simulator at %s:%d (%s)", self.host, self.port, err)
                time.sleep(1.0)
                continue
            sock.settimeout(1.0)
            rospy.loginfo("connected to the simulator at %s:%d", self.host, self.port)
            with self.send_lock:
                self.sock = sock
            self.read_loop(sock)
            with self.send_lock:
                self.sock = None
            rospy.logwarn("simulator connection lost")

    def read_loop(self, sock):
        buf = b""
        while not rospy.is_shutdown():
            try:
                chunk = sock.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                return
            if not chunk:
                return
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                if not line.strip():
                    continue
                msg = json.loads(line)
                if msg["type"] == "layout" and not self.pubs:
                    self.setup_robots(msg["layout"])
                elif msg["type"] == "state" and self.pubs:
                    self.publish_state(msg)


if __name__ == "__main__":
    rospy.init_node("hero_bridge")
    Bridge().run()
