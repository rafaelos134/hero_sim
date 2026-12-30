#!/usr/bin/env python3
"""Real-robot sumo bridge for hero_sim kit nodes, using si.local (the HeRo ArUco copy) for poses and the ring.

A kit sumo node runs unchanged, remapped to the /sumo/ namespace:
    /hero_R/odom    -> /sumo/hero_R/odom       (published here: the real robot, ring frame, kit scale)
    /hero_O/odom    -> /sumo/hero_O/odom       (published here: the opponent's tag, or a virtual one)
    /hero_R/cmd_vel -> /sumo/hero_R/cmd_vel    (read here, scaled, limited, refereed, sent to the robot)

Ring: si.local's /api/ring (the red circle; table metres, origin bottom-left, x right, y up). Ring frame: origin
at its centre, same axes, scaled by k = 0.40 / ring radius so the node always sees the kit's 0.40 m ring.
The projector ring is drawn by si.local; this bridge does not project anything.

Pose: si.local's tag pose is absolute but late (the camera stream lags ~1.6 s); the robot's wheel odometry
(/hero_R/odom, zero at power-on) is immediate but drifts. Each camera pose is matched with the wheel odometry of
the same instant (now - age - cam_latency), giving the transform odometry frame -> table; the published pose is
that transform applied to the newest wheel odometry. Without wheel odometry the camera pose is used as it is.

Referee / safety (IDLE, RUN, OUT, TIME, LOST): commands reach the robot only in RUN; OUT when the robot centre
leaves the ring; WIN when the opponent's does; TIME after round_time; LOST (zero command) while the camera has not
seen the robot for cam_timeout s. /sumo/start, /sumo/stop, /sumo/reset (std_msgs/Empty); /sumo/state (String, JSON).

    python3 sumo_bridge.py _robot:=0 _opponent:=1 _opp_tag:=4
"""
import json
import math
import threading
import time
import urllib.request
from collections import deque

import rospy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from std_msgs.msg import Empty, String

KIT_RING = 0.40   # m, the kit's ring radius
ROUND_TIME = 40.0


def wrap(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def compose(a, b):
    c, s = math.cos(a[2]), math.sin(a[2])
    return (a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], wrap(a[2] + b[2]))


def inverse(a):
    c, s = math.cos(a[2]), math.sin(a[2])
    return (-c * a[0] - s * a[1], s * a[0] - c * a[1], wrap(-a[2]))


def odom_msg(x, y, yaw, v, w, stamp):
    m = Odometry()
    m.header.stamp = stamp
    m.header.frame_id = "world"
    m.pose.pose.position.x, m.pose.pose.position.y = x, y
    m.pose.pose.orientation.z, m.pose.pose.orientation.w = math.sin(yaw / 2.0), math.cos(yaw / 2.0)
    m.twist.twist.linear.x, m.twist.twist.angular.z = v, w
    return m


class Bridge:
    def __init__(self):
        rospy.init_node("sumo_bridge")
        P = rospy.get_param
        self.robot = int(P("~robot", 0))
        self.opp = int(P("~opponent", 1))
        self.tag = int(P("~tag", self.robot))     # camera tag of the real robot
        self.opp_tag = int(P("~opp_tag", -1))     # camera tag of the opponent; -1: virtual opponent
        self.app = P("~app", "http://127.0.0.1:8091")
        self.ghost = tuple(P("~ghost", [0.18, 0.0]))   # virtual opponent, kit metres, ring frame
        self.cam_latency = float(P("~cam_latency", 1.5))
        self.cam_timeout = float(P("~cam_timeout", 1.0))
        self.v_max = float(P("~v_max", 0.10))      # m/s on the table
        self.w_max = float(P("~w_max", 2.5))       # rad/s
        self.speed_gain = float(P("~speed_gain", 1.0))
        self.round_time = float(P("~round_time", ROUND_TIME))
        self.use_wheel_odom = bool(P("~use_wheel_odom", True))
        self.alpha = float(P("~fusion_alpha", 0.3))

        self.lock = threading.Lock()
        self.ring = None                      # (cx, cy, r) table metres
        self.odom_hist = deque(maxlen=400)    # (t, x, y, yaw)
        self.odom_vw = (0.0, 0.0)
        self.T = None                         # odometry frame -> table
        self.cam = None
        self.cam_seen_t = 0.0
        self.opp_pose, self.opp_seen_t = None, 0.0
        self.cmd = (0.0, 0.0, 0.0)
        self.state, self.t_start, self.reason = "IDLE", None, ""

        self.pub_cmd = rospy.Publisher("/hero_%d/velocity_controller/cmd_vel" % self.robot, Twist, queue_size=1)
        self.pub_me = rospy.Publisher("/sumo/hero_%d/odom" % self.robot, Odometry, queue_size=1)
        self.pub_opp = rospy.Publisher("/sumo/hero_%d/odom" % self.opp, Odometry, queue_size=1)
        self.pub_state = rospy.Publisher("/sumo/state", String, queue_size=1, latch=True)
        rospy.Subscriber("/hero_%d/odom" % self.robot, Odometry, self.on_wheel, queue_size=20)
        rospy.Subscriber("/sumo/hero_%d/cmd_vel" % self.robot, Twist, self.on_cmd, queue_size=1)
        rospy.Subscriber("/sumo/start", Empty, lambda _: self.set_state("RUN", "start"))
        rospy.Subscriber("/sumo/stop", Empty, lambda _: self.set_state("IDLE", "stop"))
        rospy.Subscriber("/sumo/reset", Empty, lambda _: self.set_state("IDLE", "reset"))
        threading.Thread(target=self.poll_app, daemon=True).start()
        t0 = time.time()
        while self.ring is None and time.time() - t0 < 10 and not rospy.is_shutdown():
            time.sleep(0.1)
        if self.ring is None:
            raise SystemExit("sumo_bridge: no ring from %s/api/ring" % self.app)
        rospy.loginfo("sumo_bridge: hero_%d (tag %d) vs %s; ring centre (%.3f, %.3f) r %.3f m (k=%.2f)",
                      self.robot, self.tag, "tag %d" % self.opp_tag if self.opp_tag >= 0 else "virtual",
                      self.ring[0], self.ring[1], self.ring[2], KIT_RING / self.ring[2])

    # ---- inputs -------------------------------------------------------------------------------------------
    def on_wheel(self, m):
        q = m.pose.pose.orientation
        yaw = math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))
        with self.lock:
            self.odom_hist.append((time.time(), m.pose.pose.position.x, m.pose.pose.position.y, yaw))
            self.odom_vw = (m.twist.twist.linear.x, m.twist.twist.angular.z)

    def on_cmd(self, m):
        with self.lock:
            self.cmd = (time.time(), m.linear.x, m.angular.z)

    def odom_at(self, t):
        h = self.odom_hist
        if len(h) < 2 or t < h[0][0] - 0.05:
            return None
        for i in range(len(h) - 1, 0, -1):
            if h[i - 1][0] <= t:
                a, b = h[i - 1], h[i]
                if t >= b[0]:
                    return b[1:]
                f = (t - a[0]) / max(b[0] - a[0], 1e-6)
                return (a[1] + f * (b[1] - a[1]), a[2] + f * (b[2] - a[2]), wrap(a[3] + f * wrap(b[3] - a[3])))
        return h[0][1:]

    def poll_app(self):
        last, n = None, 0
        while not rospy.is_shutdown():
            try:
                if n % 40 == 0:  # the ring can be edited on si.local while running
                    r = json.load(urllib.request.urlopen(self.app + "/api/ring", timeout=1.0))
                    with self.lock:
                        self.ring = (float(r["cx"]), float(r["cy"]), float(r["r"]))
                n += 1
                st = json.load(urllib.request.urlopen(self.app + "/api/state", timeout=1.0))
                now = time.time()
                for rb in st["robots"]:
                    p, age = rb.get("pose"), rb.get("age")
                    if not p or age is None or age > self.cam_timeout:
                        continue
                    if rb["id"] == self.tag:
                        key = (round(p["x"], 5), round(p["y"], 5), round(p["yaw"], 5))
                        if key != last:
                            last = key
                            self.on_camera(now - float(age) - self.cam_latency, p["x"], p["y"], p["yaw"])
                    elif rb["id"] == self.opp_tag:
                        with self.lock:
                            self.opp_pose, self.opp_seen_t = (p["x"], p["y"], p["yaw"]), now
            except Exception as e:
                rospy.logwarn_throttle(5.0, "sumo_bridge: si.local: %s" % e)
            time.sleep(0.04)

    def on_camera(self, t, x, y, yaw):
        with self.lock:
            self.cam, self.cam_seen_t = (t, x, y, yaw), time.time()
            o = self.odom_at(t) if self.use_wheel_odom else None
            if o is None:
                return
            Tm = compose((x, y, yaw), inverse(o))
            if self.T is None or math.hypot(Tm[0] - self.T[0], Tm[1] - self.T[1]) > 0.10:
                self.T = Tm
            else:
                a = self.alpha
                self.T = (self.T[0] + a * (Tm[0] - self.T[0]), self.T[1] + a * (Tm[1] - self.T[1]),
                          wrap(self.T[2] + a * wrap(Tm[2] - self.T[2])))

    # ---- state --------------------------------------------------------------------------------------------
    def set_state(self, s, why):
        with self.lock:
            if s == "RUN":
                if self.state == "RUN":
                    return
                self.t_start = time.time()
            self.state, self.reason = s, why
        rospy.loginfo("sumo_bridge: %s (%s)", s, why)

    def pose_table(self):
        fresh = time.time() - self.cam_seen_t < self.cam_timeout
        if self.T is not None and self.odom_hist and time.time() - self.odom_hist[-1][0] < 0.5:
            return compose(self.T, self.odom_hist[-1][1:]), fresh
        if self.cam is not None:
            return self.cam[1:], fresh
        return None, False

    def to_ring(self, p):
        cx, cy, r = self.ring
        k = KIT_RING / r
        return ((p[0] - cx) * k, (p[1] - cy) * k, p[2])

    # ---- loop ---------------------------------------------------------------------------------------------
    def step(self):
        now = time.time()
        stamp = rospy.Time.now()
        with self.lock:
            p, fresh = self.pose_table()
            st = self.state
            v_odom, w_odom = self.odom_vw
            t_cmd, v_k, w_k = self.cmd
            k = KIT_RING / self.ring[2]
            opp = self.opp_pose if (self.opp_pose and now - self.opp_seen_t < self.cam_timeout) else None
        rp = self.to_ring(p) if p else None
        if rp:
            self.pub_me.publish(odom_msg(rp[0], rp[1], rp[2], v_odom * k, w_odom, stamp))
        if self.opp_tag >= 0:
            op = self.to_ring(opp) if opp else None
        else:
            op = (self.ghost[0], self.ghost[1], math.pi)
        if op:
            self.pub_opp.publish(odom_msg(op[0], op[1], op[2], 0.0, 0.0, stamp))

        if st == "RUN":
            if rp and math.hypot(rp[0], rp[1]) > KIT_RING:
                self.set_state("OUT", "hero_%d left the ring" % self.robot)
            elif op and self.opp_tag >= 0 and math.hypot(op[0], op[1]) > KIT_RING:
                self.set_state("WIN", "opponent left the ring")
            elif self.t_start and now - self.t_start > self.round_time:
                self.set_state("TIME", "round time %.0f s" % self.round_time)
        with self.lock:
            st = self.state
        drive = st == "RUN" and fresh and rp is not None and now - t_cmd < 0.5
        v = w = 0.0
        if drive:
            v = max(-self.v_max, min(self.v_max, v_k / k * self.speed_gain))
            w = max(-self.w_max, min(self.w_max, w_k * self.speed_gain))
        tw = Twist()
        tw.linear.x, tw.angular.z = v, w
        self.pub_cmd.publish(tw)
        t_run = (now - self.t_start) if (self.t_start and st == "RUN") else 0.0
        return {"state": st if (st != "RUN" or fresh) else "LOST", "reason": self.reason, "t": round(t_run, 1),
                "me": [round(c, 3) for c in rp] if rp else None, "opp": [round(c, 3) for c in op] if op else None,
                "cam_fresh": fresh, "fusion": self.T is not None, "cmd": [round(v, 3), round(w, 3)]}

    def run(self):
        rate = rospy.Rate(25)
        n = 0
        while not rospy.is_shutdown():
            info = self.step()
            n += 1
            if n % 5 == 0:
                self.pub_state.publish(String(json.dumps(info)))
            rate.sleep()
        self.pub_cmd.publish(Twist())


if __name__ == "__main__":
    Bridge().run()
