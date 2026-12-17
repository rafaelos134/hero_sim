# Scenarios and rules

Every scenario defines an arena, the spawn poses and a referee that keeps the score.
Coordinates are in metres in the `world` frame, with the origin at the centre of the
arena, x to the right and y up in the web view; angles are counter-clockwise.

| Scenario | Robots | Default | Ready-made nodes | Template |
|---|---|---|---|---|
| [`avoid`](#avoid-obstacle-avoidance) | 1, 2 | 1 | `avoid_example.py` (worked example) | `avoid_template.py` |
| [`goto`](#goto-goal-to-goal-navigation) | 1, 2 | 1 | `goto_example.py` (worked example) | `goto_template.py` |
| [`sumo`](#sumo) | 2 | 2 | `sumo_baseline.py` (simple opponent) | `sumo_template.py` |
| [`soccer`](#soccer) | 6 | 6 | `soccer_baseline.py` (simple opponent) | `soccer_template.py` |
| [`ctf`](#ctf-capture-the-flag) | 2, 4 | 4 | `ctf_baseline.py` (simple opponent) | `ctf_template.py` |

!!! note "Examples and baselines"
    The worked examples of `avoid` and `goto` show complete, commented solutions of the
    first exercises. The game scenarios ship **baselines** instead: opponents that are
    deliberately simple (fixed roles, no prediction, below the speed limit) so that a
    student controller has something to beat. They are not reference solutions.

## `avoid`: obstacle avoidance

![avoid](assets/media/avoid.gif){ .shot width="560" }

*`avoid_example.py` with one robot: it starts facing the cylinder, turns away from it and
then drives along the walls without touching them.*

- Square arena of 2.0 × 2.0 m with walls, and an orange cylinder of radius 0.15 m in
  the centre.
- `hero_0` starts at (−0.7, 0) facing +x; `hero_1` at (0.7, 0.4) facing −x.
- Task: keep moving without touching the cylinder, the walls or the other robot, using
  **only the lidar**. There is no score; the scoreboard shows the elapsed time.

```bash
./run.sh demo avoid -n 2
./run.sh launch avoid mode:=template robots:=1
```

## `goto`: goal-to-goal navigation

![goto](assets/media/goto.gif){ .shot width="560" }

*`goto_example.py` with two robots: each drives to the disc of its colour; when it arrives
the counter goes up and a new goal appears.*

- Square arena of 2.0 × 2.0 m with walls and no obstacles.
- Each robot has a goal, drawn as a disc of its colour and published on `/hero_N/goal`.
  A goal counts when the robot centre comes within **6 cm**; a new goal is then drawn
  at random inside ±0.75 m, at least 0.6 m away.
- `hero_0` starts at (−0.6, −0.6), `hero_1` at (0.6, 0.6).
- `/game/state`: `reached` (goals per robot) and `last_goal_time` (s taken for the last
  goal). In the web view, clicking or dragging moves the goal of the nearest robot.

```bash
./run.sh demo goto -n 2
./run.sh launch goto mode:=template
```

## `sumo`

![sumo](assets/media/sumo.gif){ .shot width="560" }

*The baseline (`hero_1`, orange) against a demo driver used only for this figure (`hero_0`,
blue), which drives straight at the opponent at the speed limit. It pushes the baseline over
the edge; the referee announces "hero_0 wins" and the orange robot drops off the ring.*

- Circular ring of radius **0.40 m**, raised 6 cm above the floor, with no wall.
- A robot loses the round when its **centre** leaves the ring: it falls off. If both
  leave at the same time the round is a draw; a round with no winner ends in a draw
  after **40 s**. After 2.5 s the robots return to the start and the next round begins.
- `hero_0` (blue) starts near (−0.18, 0) facing +x and `hero_1` (orange) near
  (0.18, 0) facing −x, with a small random offset every round.
- Both robots have the same traction: two robots pushing head-on at the same speed
  stall. Speed, angle of attack, timing and the own position in the ring decide the bout.
- `/game/state`: `wins` (per robot), `draws`, `ring_radius`, `round_time`.

```bash
./run.sh demo sumo                                   # baseline against baseline
./run.sh launch sumo robot0:=template robot1:=baseline
```

## `soccer`

![soccer](assets/media/soccer.gif){ .shot width="560" }

*The blue baseline against an untouched red template, whose robots stand still: the blue
striker pushes the ball into the red goal and the score goes to 1–0.*

- Field of 1.8 × 1.2 m (x along the length) with boards, and a goal 0.40 m wide and
  0.10 m deep in the middle of each short side.
- **Blue** (`hero_0`, `hero_1`, `hero_2`) attacks **+x**; **red** (`hero_3`, `hero_4`,
  `hero_5`) attacks **−x**. One node drives the three robots of a team.
- The ball is an orange golf ball (radius 2.14 cm, 23 g) with half the rolling friction
  of a real one: after a push it rolls about twice as far.
- A goal counts when the ball centre crosses the goal line between the posts. Robots
  and ball then return to the kick-off positions. There is no time limit and there are
  no fouls; the score accumulates until the simulator stops (or **Reset**).
- Kick-off: blue keeper at (−0.78, 0), two players near (−0.35, ±0.25); red mirrored.
- `/game/state`: `blue`, `red` (goals), `time`, `field` (`length`, `width`, `goal_width`).

```bash
./run.sh demo soccer
./run.sh launch soccer blue:=template red:=baseline
```

## `ctf`: capture the flag

![ctf](assets/media/ctf.gif){ .shot width="560" }

*Baseline against baseline, a window of the game after 52 s (red has already scored once).
The blue defender holds the red attacker, and the blue attacker carries the red flag home:
"Point for blue!", 1–1.*

- Square arena of 1.6 × 1.6 m, split at x = 0. Each half is tinted with its team colour.
- **Blue**: base and flag at (−0.62, 0), robots `hero_0` (attacker) and `hero_1`
  (defender). **Red**: base and flag at (+0.62, 0), robots `hero_2` (attacker) and
  `hero_3` (defender). With two robots (`-n 2`), `hero_0` is blue and `hero_1` red,
  both attackers.

Rules:

1. Touching the enemy flag (closer than **7 cm**) picks it up; it follows the robot.
2. Carrying it into the own base circle (radius **0.14 m** around the own flag) scores
   a point; everybody returns to the start.
3. **In its own half**, a robot that touches an opponent (closer than **10 cm**, both in
   that half) **holds** it for **4 s**: the held robot's commands are ignored while the
   game goes on for everybody else. If it carried a flag, the flag returns to its base.
4. A held robot cannot hold others, and after the release it is immune for 1.5 s.
5. **90 s** without a point is a draw and everybody returns to the start.

`/game/state`: `score` (blue, red), `tags` (times each robot was held), `held`,
`carrying` (robot carries the enemy flag), `base_x`, `base_radius`, `round_time`.

```bash
./run.sh demo ctf                                    # 2 × 2, baseline against baseline
./run.sh demo ctf -n 2                               # 1 × 1
./run.sh launch ctf blue:=template red:=baseline
```

## Robot and physics model

| Parameter | Value | Where |
|---|---|---|
| physics step | 10 ms (100 Hz) | `sim/psr_sim/world.py` `DT` |
| control and state stream | 50 Hz | `SUBSTEPS = 2` |
| ROS topics | 25 Hz | `hero_bridge.py` |
| body | cylinder, radius 0.037 m, 150 g | `ROBOT_RADIUS`, `ROBOT_MASS` |
| speed limits | 0.20 m/s, 4.0 rad/s (commands are clipped) | `V_MAX`, `W_MAX` |
| traction | 0.2 N force limit, 4 mN·m torque limit | `FORCE_MAX`, `TORQUE_MAX` |
| robot–robot friction | 0.1 (plastic shells slide) | `ROBOT_FRICTION` |
| command timeout | 0.5 s without `cmd_vel`: the robot stops | `CMD_TIMEOUT` |

Each body moves in the plane (x, y, yaw) and touches the others through Genesis 3D
contact. A robot follows the commanded body velocity through a force-limited velocity
controller, which keeps the differential-drive constraint (no sideways velocity) and
makes pushing contests depend on traction, as on the real robot.
