# Capture the flag (`ctf`)

**Goal:** take the opponent's flag to your base without being caught in the enemy half.
With four robots, each team has an **attacker** and a **defender**, and the same file drives
both (the `~role` parameter tells the node its role).

## Arena and teams

- square arena of 1.6 × 1.6 m, split in the middle at x = 0;
- **blue**: base and flag at (−0.62, 0), robots `hero_0` (attacker) and `hero_1` (defender);
- **red**: base and flag at (+0.62, 0), robots `hero_2` (attacker) and `hero_3` (defender);
- with two robots (`-n 2`), `hero_0` is blue and `hero_1` red, both attackers.

## Rules

- touching the enemy flag (closer than 7 cm) makes the robot carry it, and it follows the robot;
- taking the flag into the own base circle (radius 0.14 m around your flag) scores **one point**;
- **in your half**, touching an opponent (closer than 10 cm) **holds it still for 4 s**: its
  commands are ignored and the game goes on for everybody else. If it was carrying your flag,
  the flag returns to your base;
- a held robot cannot hold others and, after the release, it is immune for 1.5 s;
- in the opponent's half, you are the one who can be held;
- 90 s without a point is a draw, and everybody returns to the start.

## Topics

| Topic | Type | Use |
|---|---|---|
| `/hero_N/odom` | `nav_msgs/Odometry` | pose of each robot |
| `/flag/blue`, `/flag/red` | `geometry_msgs/PointStamped` | current position of each flag |
| `/hero_N/has_flag` | `std_msgs/Bool` | robot N carries the enemy flag |
| `/hero_N/laser` | `sensor_msgs/LaserScan` | the lidar also sees the other robots (optional) |
| `/hero_N/cmd_vel` | `geometry_msgs/Twist` | output |
| `/game/state` | `std_msgs/String` | JSON with `score`, `held`, `carrying` and `round_time` |

Parameters set by the launch file: `~robot` (your id), `~team` (`blue` or `red`), `~role`
(`attacker` or `defender`) and `~opponents` (list with the ids of the opponents).

## What to implement (`ctf.py`)

- **TODO 1 (ROS):** subscribe to the odometry of your robot (`self.on_me`) and of each
  opponent (`self.on_opp`, with the id in `callback_args`), to the enemy flag
  (`self.on_enemy_flag`), to your flag (`self.on_own_flag`) and to `/hero_<robot>/has_flag`
  (`self.on_has_flag`).
- **TODO 2 (control):** `compute_command(me, opponents, enemy_flag, own_flag, carrying)`
  returns `(linear_x, angular_z)`. Use `self.role` to separate the attacker and the defender.

## How to run

```bash
./run.sh run ctf                          # 2 × 2, your code in both teams
./run.sh run ctf red:=none                # only your blue team (red stands still)
./run.sh run ctf red:=ctf_baseline.py     # against the simple baseline team
./run.sh run ctf red:=ctf_v2.py           # two versions of yours, one against the other
./run.sh run ctf -n 2                     # 1 × 1
```

Arguments: `blue:=` and `red:=` take the name of a file of this folder or `none`.
`ctf_baseline.py` is a deliberately simple team: the attacker drives straight to the flag
and back, the defender waits in front of its flag and chases intruders.

## Hints

- start with the attacker against a team standing still (`red:=none`): go to the flag and back;
- the defender can stay between its own flag and the enemy attacker, moving out only when it
  crosses x = 0;
- when `own_flag` is away from your base, an opponent has your flag: chase it in your half;
- in the enemy half, the attacker should dodge the enemy defender (its odometry is in `opponents`).
