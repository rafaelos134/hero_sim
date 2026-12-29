# Teaching guide

This page collects suggestions for using hero_sim in a course: a sequence of exercises,
what to hand out, how to run the class league and its final, and where reinforcement
learning and the real robots fit. Adapt it to your own syllabus.

## Suggested sequence

| Step | Scenario | Concepts | Material |
|---|---|---|---|
| 1 | `avoid` | ROS nodes, publishers and subscribers, `LaserScan`, reactive control | `avoid_template.py`; `avoid_example.py` to discuss afterwards |
| 2 | `goto` | `Odometry`, frames and angles, proportional control, angle wrapping | `goto_template.py`; `goto_example.py` |
| 3 | `goto` with noise | noisy sensors, filtering, covariance | [Sensor noise model](noise-model.md) |
| 4 | `sumo` | interaction with an opponent, state machines | `sumo_template.py` against `sumo_baseline.py` |
| 5 | `soccer`, `ctf` | multi-robot coordination, roles, team strategy | templates against the baselines |
| 6 (optional) | `sumo` | learned controllers: PPO, self-play, export to a node | [Reinforcement learning](reinforcement-learning.md) |
| 7 (optional) | any | the same file on the robot: topics, localization, sensor differences | [Real HeRo robots](real-robot.md) |

The first two exercises fit a lab session each. The games work well as a final project in
small teams, played in the [class league](#running-the-class-league) during the project
and closed with a final.

## What to hand out

- **The student kit** (zip from the [releases](https://github.com/verlab/hero_sim/releases)):
  templates and baselines only. This is the simplest option for students on their own
  machines.
- **The repository**: everything, including the web view and the worked examples of
  `avoid` and `goto`. Useful for teaching assistants and for lab machines.

The game scenarios intentionally ship no complete solutions. If you write your own
reference controllers, keep them in a private repository or branch and run them as files,
`./run.sh demo soccer mine/soccer.py`, or by name through a launch argument (the launch
files accept any script placed in `ros_ws/src/psr_hero/scripts/`, e.g. `red:=mine` for
`soccer_mine.py`). In the league, such a folder becomes a team with `"path"`.

## Assessing exercises

- `avoid`: watch for a few minutes with one and two robots; the robot should neither touch
  anything nor get stuck. `tests/headless.py avoid` reports the minimum lidar range (0.037
  means contact) and the distance travelled.
- `goto`: count goals in a fixed time from `/game/state` (`reached`) or the scoreboard.
- Games: play against the baseline first (`./run.sh demo sumo my_sumo.py`); a controller
  that cannot beat it reliably needs more work before a tournament.
- Before any submission, `./run.sh check <folder>` applies the rules of the league (Python
  3.8 syntax, allowed imports, no `subprocess`, `socket`, `multiprocessing`, `ctypes`). The
  student kit has the same command.

Run with the sensor noise on (the default), so that controllers tuned on exact values do
not get a surprise.

## Running the class league

The league server plays the final project by itself: every minute it fetches each team's
code from Git, checks it, plays round robins headless in Docker and publishes standings,
the version of every team, match logs with tracebacks and a live view. The details are in
[League server](league.md); this is the course-level checklist.

**1. Tell the teams what to hand in.** Each team keeps, in its own Git repository, a folder
(for example `final-project/`) with `sumo.py`, `ctf.py` and `soccer.py`, written from the
templates. A commit to `main` is a submission; the tag `final` freezes the version of the
final. Before pushing, they run `./run.sh check final-project/` and play their files
against the baselines with `./run.sh demo`.

**2. Collect the repositories.** For private repositories, either ask the teams to add your
GitHub account as a collaborator (the server machine needs that account's SSH key; use
`git@github.com:...` URLs), or ask each team to add the server's SSH key as a read-only
deploy key.

**3. Write the configuration.** Copy `league/league.example.json` to `league.json`:

```json
{
  "title": "Robotics 2026/2: HeRo league",
  "games": ["sumo", "ctf", "soccer"],
  "folder": "final-project",
  "poll_seconds": 60,
  "teams": [
    {"name": "Team A", "repo": "git@github.com:team-a/hero-project.git"},
    {"name": "Team B", "repo": "https://github.com/team-b/hero-project.git"},
    {"name": "Reference", "path": "reference/", "podium": false},
    {"name": "Baseline", "baseline": true, "podium": false}
  ]
}
```

A reference agent of your own (`"path"`) or the baselines play every match but stay off the
podium. Durations, noise, points and the number of matches played at once are optional
keys (see [Configure the league](league.md#2-configure-the-league)).

**4. Start the league** on a machine that stays on (any Linux machine with Docker; each
parallel match takes about one CPU core and 1.2 GB of RAM):

```bash
./run.sh setup                    # once: the images
./run.sh league league.json       # the web page at http://localhost:8800
```

The server keeps playing cycle after cycle and picks up new commits by itself. Results are
kept in `league_data/`, so it can be stopped with `Ctrl-C` and started again at any time.
To survive reboots, run it as a [systemd service](league.md#keep-it-running).

**5. Open the page to the class with Tailscale.** The page listens only on the server
machine; [Tailscale](https://tailscale.com/) gives it an HTTPS address without opening
ports on the university network:

```bash
curl -fsSL https://tailscale.com/install.sh | sh     # install, once
sudo tailscale up                                   # log in
# in https://login.tailscale.com/admin/dns: turn on MagicDNS and HTTPS certificates
sudo tailscale serve --bg --https=10000 http://127.0.0.1:8800    # students in your tailnet
# or, for anyone with the link (Funnel must be allowed for the machine):
# sudo tailscale funnel --bg --https=10000 http://127.0.0.1:8800
```

Send the class the address `https://<machine>.<tailnet>.ts.net:10000/` (for example
`https://ryzen.tail1234.ts.net:10000/`). With `serve`, students install Tailscale and join
your tailnet; with `funnel`, they need nothing. `tailscale serve status` shows what is
published and `sudo tailscale serve --https=10000 off` stops it.

**6. Play the final.** After the deadline, the teams tag their version (`git tag final &&
git push --tags`) and you run one round robin with those tags:

```bash
./run.sh league league.json --final
```

In the final a missing or invalid file loses the match. The results go to
`league_data/final/` and appear on the same page.

**A possible calendar.** Open the league at the start of the project, so that the teams use
it as a continuous test against each other; announce that the league standings are for
feedback only and that the grade comes from the final (and from your own assessment of
the code). The server exposes problems that the teams' own tests do not show, such as a
crash that only happens against one opponent: point them to the match logs.

## Playing single matches by hand

To show a match on the projector, or without the league server, run the two files
directly. The referee keeps the score in the web view and on `/game/state`, so a match
needs no extra tooling.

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

## Reinforcement learning in the course

The node template does not fix the algorithm, so a team may hand in a learned policy.
`./run.sh train sumo` trains one with PPO on thousands of rings in parallel on a GPU
(phase 1 takes about 1.5 minutes on an RTX 5070 Ti), and `./run.sh export sumo` turns it
into a single `sumo.py` that runs with numpy and passes `./run.sh check`. From there it is
played, submitted and assessed like any other file. See
[Reinforcement learning](reinforcement-learning.md); the other games can follow the same
pattern.

## Taking the controllers to the real robots

The simulator uses the message types of the real HeRo, and `./run.sh real my_sumo.py
_robot:=0 _opponent:=1` runs a file unchanged on robots driven by
[hero_common](https://github.com/verlab/hero_common), with the overhead AprilTag tracker
for the arena pose. Plan a session to show the students what changes: the laser has 16
values at about 5 Hz, the pose comes from the tracker, and pushing depends on traction. See
[Real HeRo robots](real-robot.md).

## Adapting the scenarios

Rules live in one file per scenario (`sim/psr_sim/scenarios/`), with the constants at the
top (field size, hold time, round time). Physical parameters of the robot are in
`sim/psr_sim/world.py`. See [Simulator architecture](architecture.md) for adding a new
scenario.
