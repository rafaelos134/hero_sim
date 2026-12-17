# Sumo (`sumo`)

**Goal:** push the opponent out of the circular ring without leaving it yourself.

## Rules

- the ring has a radius of **0.40 m**, centre at (0, 0), and is raised 6 cm above the
  floor; there is no wall;
- a robot loses the round when its **centre** leaves the ring (it falls). If both leave
  together, the round is a draw;
- a round with no winner ends in a draw after **40 s**;
- `hero_0` (blue) starts at (−0.18, ~0) facing +x and `hero_1` (orange) at (0.18, ~0) facing
  −x, with small random offsets every round;
- after each round the robots return to the start and the game goes on;
- both robots have the same traction: a head-on push tends to a stalemate. Angle of attack,
  timing and the own position in the ring make the difference.

## Topics

| Topic | Type | Use |
|---|---|---|
| `/hero_N/odom` | `nav_msgs/Odometry` | pose of your robot and of the opponent; `twist.twist.linear.x` is your speed |
| `/hero_N/laser` | `sensor_msgs/LaserScan` | the lidar also sees the opponent (optional) |
| `/hero_N/cmd_vel` | `geometry_msgs/Twist` | output |
| `/game/state` | `std_msgs/String` | JSON with `wins`, `draws` and `round_time` |

## What to implement (`sumo.py`)

- **TODO 1 (ROS):** subscribe to the odometry of your robot (`~robot`, callback
  `self.on_me`) and of the opponent (`~opponent`, callback `self.on_opp`).
- **TODO 2 (control):** `compute_command(me, opp, speed, now)` returns `(linear_x, angular_z)`;
  `me` and `opp` are `(x, y, yaw)`, `speed` is your forward speed and `now` the time in seconds.

## How to run

```bash
./run.sh run sumo                               # your code on both robots
./run.sh run sumo robot1:=none                  # only hero_0; hero_1 stands still (good to start)
./run.sh run sumo robot1:=sumo_baseline.py      # against the simple baseline opponent
./run.sh run sumo robot1:=sumo_v2.py            # two versions of yours, one against the other
```

Arguments: `robot0:=` and `robot1:=` take the name of a file of this folder or `none`.
`sumo_baseline.py` is a deliberately simple opponent: it drives at you and turns back near
the edge.

## Hints

- start with the opponent standing still (`robot1:=none`) and push it out;
- use the distance of your robot to the centre (`math.hypot(x, y)`) to avoid leaving alone;
- pushing in the direction that takes the opponent to the nearest edge works better than
  pushing towards its centre;
- two identical nodes can lock each other: try different strategies.
