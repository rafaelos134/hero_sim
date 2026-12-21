# ROS interface

The bridge node `/hero_bridge` (package `psr_hero`, ROS 1 Noetic) connects to the
simulator and exposes the robots with the topic names of the real HeRo. `N` runs from
0 to the number of robots minus 1. All topics are published at **25 Hz**.

![ROS topics](assets/topics.svg)

## Per robot

| Topic | Type | Direction | Content |
|---|---|---|---|
| `/hero_N/cmd_vel` | `geometry_msgs/Twist` | you → robot | `linear.x` (m/s) and `angular.z` (rad/s); limits 0.20 m/s and 4.0 rad/s, larger values are clipped. Without a new command for 0.5 s the robot stops, like the firmware. |
| `/hero_N/velocity_controller/cmd_vel` | `geometry_msgs/Twist` | you → robot | same as above (the topic name of the real robot) |
| `/hero_N/odom` | `nav_msgs/Odometry` | robot → you | `header.frame_id = world`, `child_frame_id = hero_N/base_link`; pose (x, y, yaw as a quaternion about z) and twist (`linear.x` forward speed, `angular.z` turn rate), with [noise](noise-model.md) and the current variances in `pose.covariance` and `twist.covariance` |
| `/hero_N/laser` | `sensor_msgs/LaserScan` | robot → you | `frame_id = hero_N/laser_link`; 8 ranges, see below |
| `/hero_N/led` | `std_msgs/ColorRGBA` | you → robot | colour of the robot's hat in the web view (r, g, b in 0..1) |
| `/hero_N/goal` | `geometry_msgs/PointStamped` | → you | current goal in `world` (`goto` only) |
| `/hero_N/has_flag` | `std_msgs/Bool` | → you | robot N carries the enemy flag (`ctf` only) |

On a real HeRo the arena pose comes from an overhead AprilTag tracker fused with the
wheel odometry, on `/hero_N/pose`, and the laser has 16 values at about 5 Hz; the
simulator publishes the pose on `/hero_N/odom` with comparable noise. `./run.sh real`
bridges the difference: see [Real HeRo robots](real-robot.md).

### The 8-beam lidar

| Field | Value |
|---|---|
| `angle_min` | −π |
| `angle_increment` | π/4 |
| `angle_max` | 3π/4 |
| `range_min` | 0.037 m (the body radius) |
| `range_max` | 0.5 m |
| `scan_time` | 0.04 s |

Beam `k` points at `−π + k·π/4` from the robot heading, counter-clockwise positive:

```
                front
                  4
           5      ▲      3
   left    6   (robot)   2   right
           7             1
                  0
                 back
```

| Beam | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| angle | 180° | −135° | −90° | −45° | 0° | +45° | +90° | +135° |
| looks | back | back right | right | front right | front | front left | left | back left |

- Distances are measured from the robot **centre**: touching a wall reads about 0.037 m.
- A beam that hits nothing reports exactly **0.5 m** (`range_max`), never `inf`.
- The beams see walls, obstacles, other robots and the ball, but not painted floor
  markings, flags or goals.

## Scenario topics

| Topic | Type | Scenario | Content |
|---|---|---|---|
| `/ball/odom` | `nav_msgs/Odometry` | `soccer` | ball position in `pose.pose.position` and velocity in `twist.twist.linear` (x and y, **world** frame), with noise |
| `/flag/blue`, `/flag/red` | `geometry_msgs/PointStamped` | `ctf` | current position of each flag, at its base or carried, with noise |
| `/game/state` | `std_msgs/String` | all | JSON document, see below |

## `/game/state`

A JSON string with the referee state, plus `t` (simulated time, s) and `message` (the
referee's banner, e.g. `"Goal for blue!"`, empty most of the time).

| Scenario | Fields |
|---|---|
| `avoid` | `t`, `message` |
| `goto` | `reached` (goals per robot), `last_goal_time` (s per robot) |
| `sumo` | `wins` ([hero_0, hero_1]), `draws`, `ring_radius`, `round_time` |
| `soccer` | `blue`, `red`, `time`, `field` (`length`, `width`, `goal_width`) |
| `ctf` | `score` ([blue, red]), `tags`, `held`, `carrying` (per robot), `base_x`, `base_radius`, `round_time` |

```python
import json
from std_msgs.msg import String

def on_state(msg):
    game = json.loads(msg.data)
    rospy.loginfo("score %s at t = %.1f s", game.get("score"), game["t"])

rospy.Subscriber("/game/state", String, on_state)
```

## Bridge parameters

| Parameter | Default | Meaning |
|---|---|---|
| `~host` | `sim` (`PSR_SIM_HOST`) | simulator host name |
| `~port` | `11312` (`PSR_SIM_PORT`) | simulator TCP port |
| `~noise` | `1` (`PSR_NOISE`) | sensor noise on (1) or off (0) |
| `~noise_seed` | none | seed of the noise generator, for repeatable runs |

`bridge.launch` reads the environment variables in parentheses; `./run.sh` passes
`PSR_NOISE` through.

## Helpers: `psr_hero.utils`

```python
from psr_hero.utils import V_MAX, W_MAX, beam_angle, clamp, pose_from_odom, wrap_angle
```

| Name | Purpose |
|---|---|
| `V_MAX`, `W_MAX` | speed limits, 0.2 m/s and 4 rad/s |
| `pose_from_odom(msg)` | `(x, y, yaw)` of an `Odometry` message |
| `yaw_from_quaternion(q)` | yaw of a `Quaternion` that only rotates about z |
| `wrap_angle(a)` | angle wrapped to `[-π, π)` |
| `clamp(x, lo, hi)` | `x` limited to `[lo, hi]` |
| `beam_angle(k)` | angle (rad) of lidar beam `k` in the robot frame |
| `LIDAR_*` | beam count, first angle, step, minimum and maximum range |
