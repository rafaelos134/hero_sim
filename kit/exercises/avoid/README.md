# Obstacle avoidance (`avoid`)

**Goal:** keep the robot moving around the arena without touching the central cylinder or
the walls, using **only the lidar**.

## Arena

- square, 2.0 × 2.0 m, centre at (0, 0), with walls;
- orange cylinder of radius 0.15 m in the centre;
- `hero_0` starts at (−0.7, 0) facing +x;
- there is no score, only the elapsed time. The result is judged by eye: the robot should
  move without colliding and without getting stuck.

## Topics

| Topic | Type | Use |
|---|---|---|
| `/hero_N/laser` | `sensor_msgs/LaserScan` | input: 8 distances in `msg.ranges` |
| `/hero_N/cmd_vel` | `geometry_msgs/Twist` | output: `linear.x` and `angular.z` |

The beam indices are in the main README: beam 4 points forward, beams 3 and 5 point 45° to
the right and to the left, and beam 0 points backwards. A beam with no obstacle reads 0.5 m.

## What to implement (`avoid.py`)

- **TODO 1 (ROS):** in `__init__`, subscribe to `/hero_<robot>/laser` with type `LaserScan`
  and callback `self.on_scan`; in `on_scan`, store the message in `self.scan`.
- **TODO 2 (control):** `compute_command(ranges)` receives the list of 8 distances and
  returns `(linear_x, angular_z)`.

The `~robot` parameter (always 0 in this exercise) is set by the launch file.

## How to run

```bash
./run.sh run avoid
```

Optional argument: `script:=other.py` runs another file of this folder.

## Hints

- start with a simple rule: constant speed and a turn towards the side with more free space;
- reduce the linear speed as the distance ahead shrinks, so that the robot does not collide
  before finishing the turn;
- compare the sum of the left beams (5, 6) with the sum of the right beams (3, 2) to choose
  the direction of the turn;
- a purely reactive strategy can oscillate in corners. Watch the behaviour and tune the gains.
