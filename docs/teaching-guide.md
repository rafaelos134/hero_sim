# Teaching guide

This page collects suggestions for using hero_sim in a course: a sequence of exercises,
what to hand out, and how to run a class tournament. Adapt it to your own syllabus.

## Suggested sequence

| Step | Scenario | Concepts | Material |
|---|---|---|---|
| 1 | `avoid` | ROS nodes, publishers and subscribers, `LaserScan`, reactive control | `avoid_template.py`; `avoid_example.py` to discuss afterwards |
| 2 | `goto` | `Odometry`, frames and angles, proportional control, angle wrapping | `goto_template.py`; `goto_example.py` |
| 3 | `goto` with noise | noisy sensors, filtering, covariance | [Sensor noise model](noise-model.md) |
| 4 | `sumo` | interaction with an opponent, state machines | `sumo_template.py` against `sumo_baseline.py` |
| 5 | `soccer`, `ctf` | multi-robot coordination, roles, team strategy | templates against the baselines |

The first two exercises fit a lab session each. The games work well as a final project in
small teams.

## What to hand out

- **The student kit** (zip from the [releases](https://github.com/verlab/hero_sim/releases)):
  templates and baselines only. This is the simplest option for students on their own
  machines.
- **The repository**: everything, including the web view and the worked examples of
  `avoid` and `goto`. Useful for teaching assistants and for lab machines.

The game scenarios intentionally ship no complete solutions. If you write your own
reference controllers, keep them in a private repository or branch and run them with
`./run.sh node <file>.py` or through a launch argument (the launch files accept any
script name placed in `ros_ws/src/psr_hero/scripts/`, e.g. `red:=mine` for `soccer_mine.py`).

## Assessing exercises

- `avoid`: watch for a few minutes with one and two robots; the robot should neither touch
  anything nor get stuck. `tests/headless.py avoid` reports the minimum lidar range (0.037
  means contact) and the distance travelled.
- `goto`: count goals in a fixed time from `/game/state` (`reached`) or the scoreboard.
- Games: play against the baseline first; a controller that cannot beat it reliably needs
  more work before a tournament.

Run with the sensor noise on (the default), so that controllers tuned on exact values do
not get a surprise.

## Running a class tournament

For a league that runs by itself during the project, with the teams' code fetched from
Git, checked, played and published on a web page, use the [League server](league.md).
The steps below run single matches by hand, for example on the projector in class.

The referee keeps the score in the web view and on `/game/state`, so a match needs no
extra tooling.

1. Collect one file per team. The quickest way is to pass the files directly:
   `./run.sh demo sumo team_a/sumo.py robot1:=team_b/sumo.py`. Otherwise name them after
   the team (e.g. `sumo_team_a.py`) and copy them into `ros_ws/src/psr_hero/scripts/` with
   `chmod +x`.
2. Start the scenario on the projector machine: `./run.sh up sumo` (or `soccer`, `ctf`).
3. Start each side, from two terminals:

    ```bash
    ./run.sh node sumo_team_a.py _robot:=0 _opponent:=1
    ./run.sh node sumo_team_b.py _robot:=1 _opponent:=0
    ```

    or with the launch file, which takes the suffix of the script name:

    ```bash
    ./run.sh launch sumo robot0:=team_a robot1:=team_b
    ./run.sh launch soccer blue:=team_a red:=team_b
    ./run.sh launch ctf blue:=team_a red:=team_b
    ```

4. **Reset** in the web view restarts the score between matches; swap sides for the
   return match.

Suggested formats: best of five rounds in `sumo`; fixed time (e.g. 5 minutes) in
`soccer` and `ctf`, with the goal or point difference as the tie-breaker; a round robin for
up to eight teams, then a knockout. For repeatable conditions, fix the noise seed of the
bridge (`_noise_seed:=<n>`) and the simulator seed (`python -m psr_sim --seed <n>`).

Running two teams on different computers is not covered by the current version: both
nodes run against the same ROS master, on the machine that runs the simulator.

## Adapting the scenarios

Rules live in one file per scenario (`sim/psr_sim/scenarios/`), with the constants at the
top (field size, hold time, round time). Physical parameters of the robot are in
`sim/psr_sim/world.py`. See [Simulator architecture](architecture.md) for adding a new
scenario.
