# Goal-to-goal navigation (`goto`)

**Goal:** drive the robot to the goal and then to the next goal drawn by the simulator, as
many times as possible. A goal counts when the robot centre gets within **6 cm** of it.

## Arena

- square, 2.0 × 2.0 m, centre at (0, 0), with no inner obstacles;
- goals are drawn at random inside the ±0.75 m square and appear as spheres of the robot colour;
- `hero_0` starts at (−0.6, −0.6);
- the scoreboard shows how many goals the robot has reached.

## Topics

| Topic | Type | Use |
|---|---|---|
| `/hero_N/odom` | `nav_msgs/Odometry` | input: pose `(x, y, yaw)` with `pose_from_odom(msg)` |
| `/hero_N/goal` | `geometry_msgs/PointStamped` | input: current goal in `msg.point.x`, `msg.point.y` |
| `/hero_N/cmd_vel` | `geometry_msgs/Twist` | output |
| `/game/state` | `std_msgs/String` | JSON with `reached` (goals reached) and `last_goal_time` |

## What to implement (`goto.py`)

- **TODO 1 (ROS):** subscribe to `/hero_<robot>/odom` (`Odometry`, callback `self.on_odom`)
  and to `/hero_<robot>/goal` (`PointStamped`, callback `self.on_goal`); store `self.pose`
  and `self.goal`.
- **TODO 2 (control):** `compute_command(pose, goal)` returns `(linear_x, angular_z)` that
  drive the robot from `pose = (x, y, yaw)` to `goal = (x, y)`.

## How to run

```bash
./run.sh run goto
```

Optional argument: `script:=other.py`.

## Hints

- compute the distance and the bearing to the goal (`math.atan2`) and the heading error with
  `wrap_angle`;
- a proportional controller on the heading error, with the linear speed reduced when the
  error is large, already works well;
- saturate the commands at `V_MAX` and `W_MAX` with `clamp`.
