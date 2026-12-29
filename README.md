# hero_sim

[![CI](https://github.com/rafaelos134/hero_sim/actions/workflows/ci.yml/badge.svg)](https://github.com/rafaelos134/hero_sim/actions/workflows/ci.yml)
[![Docs](https://github.com/rafaelos134/hero_sim/actions/workflows/docs.yml/badge.svg)](https://rafaelos134.github.io/hero_sim/)
[![Release](https://img.shields.io/github/v/release/verlab/hero_sim?sort=semver)](https://github.com/verlab/hero_sim/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A teaching platform for the [HeRo](https://github.com/verlab/hero_common) swarm robot:
a simulator for ROS and mobile robot navigation, exercises from obstacle avoidance to
multi-robot games, a league server that runs a class competition from the teams' Git
repositories, and a reinforcement-learning pipeline whose policies run as ordinary
controller files. Physics runs in [Genesis](https://genesis-world.readthedocs.io/),
control runs in **ROS 1 Noetic** (Python), and one script starts everything in Docker on
Linux, macOS (Intel or Apple Silicon) and Windows (WSL2), with or without a GPU.

Controllers use the message types and topic names of the real robot: they publish
`/hero_N/cmd_vel` and read `/hero_N/laser` and `/hero_N/odom`. On the real HeRo the
command, the arena pose and the laser come on slightly different topics
(`velocity_controller/cmd_vel`, the AprilTag pose on `/hero_N/pose`, a 16-value laser);
`./run.sh real` remaps them, so the same file runs on the robot without changes.

<p align="center">
  <img src="docs/assets/media/sumo.gif" width="32%" alt="Sumo: one robot pushes the other off the raised ring">
  <img src="docs/assets/media/soccer.gif" width="32%" alt="Robot soccer: the blue baseline scores against a standing red team">
  <img src="docs/assets/media/ctf.gif" width="32%" alt="Capture the flag, two against two: the blue attacker brings the red flag home">
</p>

**Documentation:** <https://rafaelos134.github.io/hero_sim/>

This is a fork of [verlab/hero_sim](https://github.com/verlab/hero_sim) with the class
league server, the reinforcement-learning pipeline and the real-robot adapter; the
documentation of the original is at <https://verlab.github.io/hero_sim/>.

## Quick start

Requirement: [Docker](https://docs.docker.com/get-docker/) (Docker Desktop on macOS
and Windows; on Windows run the commands in a WSL2 terminal).

```bash
git clone https://github.com/rafaelos134/hero_sim.git
cd hero_sim

./run.sh setup            # build the images (first time: a few minutes)
./run.sh demo avoid       # start the simulator, open http://localhost:8765, run the example
```

Stop with `Ctrl-C` and `./run.sh down`. `./run.sh help` lists every command.

Run your own controller file against the baseline, check it against the league rules,
and, for the teacher, run the class league:

```bash
./run.sh demo sumo my_sumo.py                  # your file drives hero_0, the baseline hero_1
./run.sh demo soccer my_soccer.py red:=old.py  # against another file
./run.sh check final-project/                  # sumo.py, ctf.py, soccer.py: the league rules
./run.sh league league.json                    # teacher: the league server and its web page
./run.sh train sumo --phase 1 --name p1        # reinforcement learning (GPU)
./run.sh real my_sumo.py _robot:=0 _opponent:=1   # the same file on real HeRo robots
```

Guides: [League server](docs/league.md) (with Tailscale to open the page to the class),
[Teaching guide](docs/teaching-guide.md), [Reinforcement learning](docs/reinforcement-learning.md),
[Real HeRo robots](docs/real-robot.md).

<p align="center"><img src="docs/assets/media/web-goto.gif" width="720" alt="Web view: two robots in the goto scenario"></p>

## Scenarios

| | Scenario | Robots | Task | Ready-made nodes | Student template |
|---|---|---|---|---|---|
| <img src="docs/assets/media/avoid.png" width="150"> | `avoid` | 1 or 2 | drive around without touching the central cylinder, the walls or the other robot, using only the lidar | `avoid_example.py` | `avoid_template.py` |
| <img src="docs/assets/media/goto.png" width="150"> | `goto` | 1 or 2 | reach goal after goal; a new goal appears when the robot arrives (click on the web view to move it) | `goto_example.py` | `goto_template.py` |
| <img src="docs/assets/media/sumo.png" width="150"> | `sumo` | 2 | push the other robot out of a raised ring of radius 0.40 m | `sumo_baseline.py` | `sumo_template.py` |
| <img src="docs/assets/media/soccer.png" width="150"> | `soccer` | 6 | three against three with a golf ball; blue (`hero_0..2`) attacks +x, red (`hero_3..5`) attacks −x | `soccer_baseline.py` | `soccer_template.py` |
| <img src="docs/assets/media/ctf.png" width="150"> | `ctf` | 4 or 2 | capture the flag: take the enemy flag to your base; in your half, touching an opponent holds it for 4 s | `ctf_baseline.py` | `ctf_template.py` |

`avoid` and `goto` ship worked examples. The game scenarios ship **baselines**:
deliberately simple opponents to play against, not reference solutions.

```bash
./run.sh demo goto -n 2                         # two robots, worked example
./run.sh demo sumo                              # baseline against baseline
./run.sh up sumo                                # simulator + ROS only
./run.sh launch sumo robot0:=template robot1:=baseline
./run.sh launch soccer blue:=template red:=baseline
./run.sh launch ctf blue:=template red:=baseline
./run.sh node sumo_template.py _robot:=0 _opponent:=1
```

Launch arguments: `mode:=example|template` (`avoid`, `goto`), `robot0:=`/`robot1:=`
(`sumo`) and `blue:=`/`red:=` (`ctf`, `soccer`), each `baseline`, `template`, `none` or
a controller file (`robot1:=my_sumo.py`).
Rules and arenas: [Scenarios](https://rafaelos134.github.io/hero_sim/scenarios/).

## Architecture

![Architecture](docs/assets/architecture.svg)

The simulator steps Genesis at 100 Hz, runs the referee and the lidar model, and
streams the state as JSON lines over TCP at 50 Hz. The bridge turns it into ROS
topics at 25 Hz, adds sensor noise and sends velocity commands back. Details:
[Simulator architecture](https://rafaelos134.github.io/hero_sim/architecture/).

## ROS interface

| Topic | Type | Direction | Content |
|---|---|---|---|
| `/hero_N/cmd_vel` | `geometry_msgs/Twist` | you → robot | `linear.x` (m/s, max 0.20) and `angular.z` (rad/s, max 4.0); the robot stops after 0.5 s without a command. `/hero_N/velocity_controller/cmd_vel` (real robot name) also works. |
| `/hero_N/odom` | `nav_msgs/Odometry` | robot → you | pose in the `world` frame (x, y, yaw) and velocities, with noise; current variances in the covariance |
| `/hero_N/laser` | `sensor_msgs/LaserScan` | robot → you | 8 beams, 0.037 to 0.5 m; beam `k` points at `−π + k·π/4`, beam 4 forward |
| `/hero_N/led` | `std_msgs/ColorRGBA` | you → robot | hat colour in the web view |
| `/hero_N/goal` | `geometry_msgs/PointStamped` | → you | current goal (`goto`) |
| `/ball/odom` | `nav_msgs/Odometry` | → you | ball position and velocity, world frame (`soccer`) |
| `/flag/blue`, `/flag/red` | `geometry_msgs/PointStamped` | → you | flag positions (`ctf`) |
| `/hero_N/has_flag` | `std_msgs/Bool` | → you | robot N carries the enemy flag (`ctf`) |
| `/game/state` | `std_msgs/String` | → you | JSON with score, time and round information |

`N` runs from 0 to the number of robots minus 1. Per-scenario fields of
`/game/state`: [ROS interface](https://rafaelos134.github.io/hero_sim/ros-interface/).

![ROS topics](docs/assets/topics.svg)

## Sensor noise

Odometry, lidar, ball and flag positions carry zero-mean Gaussian noise whose
standard deviation drifts slowly (time scale 5 s) between a minimum and a maximum,
independently per robot and sensor. `PSR_NOISE=0 ./run.sh up <scenario>` gives
the exact values.

| Quantity | σ drifts between | Largest error |
|---|---|---|
| position in `/hero_N/odom` (x and y) | 1 and 5 cm | 15 cm |
| heading in `/hero_N/odom` | 1° and 5° | 15° |
| speeds in `/hero_N/odom` | 0.5 and 2 cm/s; 0.02 and 0.1 rad/s | 3 σ_max |
| each beam of `/hero_N/laser` | 2 and 8 mm | 2.4 cm |
| `/ball/odom` position and velocity | 0.5 and 2 cm; 0.5 and 2 cm/s | 6 cm; 6 cm/s |
| `/flag/blue`, `/flag/red` | 0.5 and 2 cm | 6 cm |

A beam that hits nothing still reports exactly 0.5 m. More in
[Sensor noise model](https://rafaelos134.github.io/hero_sim/noise-model/).

## Student kit

`tools/build_kit.sh` builds `dist/hero_sim-kit-v<version>.zip`, a self-contained kit
for students: slim simulator image with the Genesis 3D window, one folder per
exercise with the template and a README, and the baselines as opponents. Each
release attaches the zip. See [Student kit](https://rafaelos134.github.io/hero_sim/student-kit/).

## Repository layout

```
run.sh                  entry point (setup, up, demo, launch, node, shell, check, league, train, real, ...)
docker/                 simulator and ROS images, compose files (CPU and GPU)
sim/psr_sim/            simulator: Genesis world, lidar, scenarios and referee, TCP hub, web view
sim/assets/hero/        HeRo meshes (CC BY-NC-SA 4.0, see NOTICE.md)
ros_ws/src/psr_hero/    ROS package: bridge, noise model, examples, baselines, templates, launch files
league/hero_league/     league server: Git polling, checks, matches in Docker, web page
rl/                     reinforcement learning for sumo: batched Genesis env, PPO, export to one file
kit/                    student kit sources (assembled by tools/build_kit.sh)
tests/                  unit tests (no Genesis, no ROS), headless controller runs, Docker end-to-end
tools/                  kit builder and documentation media scripts
docs/                   documentation site (MkDocs Material)
```

## Development

```bash
pip install pytest numpy ruff
pytest                      # unit tests: geometry, referees, noise model, controllers
ruff check .
tests/e2e.sh sumo 30 robot0:=template robot1:=baseline   # Docker end to end
```

Versioning, CI and the release process: [Development](https://rafaelos134.github.io/hero_sim/development/).
Changes: [CHANGELOG.md](CHANGELOG.md).

## Citation

If you use hero_sim in teaching or research, please cite it ([CITATION.cff](CITATION.cff)):

> Paulo Rezeck. *hero_sim: a Genesis simulator of HeRo swarm robots for ROS teaching*.
> VeRLab, DCC/UFMG, 2026. <https://github.com/verlab/hero_sim>

If you also use the HeRo robot, please cite the HeRo papers:

- P. Rezeck, H. Azpúrua, M. F. S. Corrêa, L. Chaimowicz. *HeRo 2.0: a low-cost robot for
  swarm robotics research*. Autonomous Robots 47(7):879–903, 2023.
  [doi:10.1007/s10514-023-10100-0](https://doi.org/10.1007/s10514-023-10100-0)
- P. A. F. Rezeck, H. Azpúrua, L. Chaimowicz. *HeRo: An open platform for robotics research
  and education*. LARS/SBR 2017, IEEE, pp. 1–6.
  [doi:10.1109/SBR-LARS-R.2017.8215317](https://doi.org/10.1109/SBR-LARS-R.2017.8215317)

```bibtex
@article{rezeck2023hero,
  author  = {Rezeck, Paulo and Azp{\'u}rua, H{\'e}ctor and Corr{\^e}a, Maur{\'i}cio F. S. and Chaimowicz, Luiz},
  title   = {{HeRo} 2.0: a low-cost robot for swarm robotics research},
  journal = {Autonomous Robots},
  volume  = {47},
  number  = {7},
  pages   = {879--903},
  year    = {2023},
  doi     = {10.1007/s10514-023-10100-0}
}

@inproceedings{rezeck2017hero,
  author    = {Rezeck, Paulo A. F. and Azp{\'u}rua, H{\'e}ctor and Chaimowicz, Luiz},
  title     = {{HeRo}: An open platform for robotics research and education},
  booktitle = {2017 Latin American Robotics Symposium (LARS) and 2017 Brazilian Symposium on Robotics (SBR)},
  pages     = {1--6},
  year      = {2017},
  publisher = {IEEE},
  doi       = {10.1109/SBR-LARS-R.2017.8215317}
}
```

## License

The code is released under the [MIT License](LICENSE).

The HeRo 3D models in `sim/assets/hero/` (body, wheel, hat and flag meshes) come from
[verlab/hero_common](https://github.com/verlab/hero_common) and are licensed under
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/): they may be
used for non-commercial purposes only, with attribution, and derivatives must use
the same license. See [NOTICE.md](NOTICE.md).

Developed at [VeRLab](https://www.verlab.dcc.ufmg.br/), Department of Computer
Science (DCC), Universidade Federal de Minas Gerais (UFMG).
