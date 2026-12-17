# Robot soccer (`soccer`)

**Goal:** score goals. Each team has three robots, and **one node drives all three**.

## Field and rules

- field of 1.8 × 1.2 m (x along the length), centre at (0, 0), surrounded by boards;
- goals 0.40 m wide in the middle of each short side;
- **blue** (`hero_0`, `hero_1`, `hero_2`) attacks **+x**; **red** (`hero_3`, `hero_4`,
  `hero_5`) attacks **−x**;
- the ball is an orange golf ball (radius 2.1 cm) that moves when the robots push it;
- a goal counts when the ball centre crosses the goal line between the posts. After a goal,
  robots and ball return to the kick-off positions;
- there is no game time and there are no fouls. The score accumulates until the simulator closes.

Blue kick-off positions: keeper at (−0.78, 0) and two players near (−0.35, ±0.25), all
facing +x. Red is mirrored.

## Topics

| Topic | Type | Use |
|---|---|---|
| `/hero_N/odom` | `nav_msgs/Odometry` | pose of each of the six robots (N = 0 to 5) |
| `/ball/odom` | `nav_msgs/Odometry` | ball position in `pose.pose.position` and velocity in `twist.twist.linear` (world frame) |
| `/hero_N/cmd_vel` | `geometry_msgs/Twist` | output, one topic per robot of your team |
| `/game/state` | `std_msgs/String` | JSON with `blue`, `red` (score) and the field size |

## What to implement (`soccer.py`)

- **TODO 1 (ROS):** subscribe to `/hero_<i>/odom` for the six robots (callback
  `self.on_odom`, passing `i` in `callback_args`) and to `/ball/odom` (callback `self.on_ball`).
- **TODO 2 (control):** `compute_commands(poses, ball)` returns a list with three
  `(linear_x, angular_z)` pairs, one per robot of `self.ids`. `self.attack` is +1 (blue) or −1 (red).

The `~team` parameter (`blue` or `red`) is set by the launch file.

## How to run

```bash
./run.sh run soccer                              # your code in both teams
./run.sh run soccer red:=none                    # only your blue team
./run.sh run soccer red:=soccer_baseline.py      # against the simple baseline team
./run.sh run soccer red:=soccer_v2.py            # two versions of yours, one against the other
```

Arguments: `blue:=` and `red:=` take the name of a file of this folder or `none`.
`soccer_baseline.py` is a deliberately simple team: a keeper on the goal line, a striker
that pushes the ball and a defender that waits in its half.

## Hints

- start with a single striker: put the robot behind the ball, on the ball–goal line, then advance;
- give the other two fixed roles (keeper between the ball and the own goal, support or marking);
- avoid the three robots chasing the ball at the same time, they get in each other's way;
- two teams with the same code tend to draw: test against a different version.
