# Changelog

All notable changes to this project are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
The version lives in `sim/psr_sim/__init__.py` (`__version__`).

## [Unreleased]

### Added

- `./run.sh demo <scenario> <file.py>` runs a controller file from anywhere on the host
  against the baseline; launch arguments accept files too (`robot1:=other.py`,
  `red:=other.py`). `psr_hero/run_file.py` runs a file outside the package with the node
  name and parameters of the launch file.
- League server (`league/hero_league`, `./run.sh league`): fetches each team's controllers
  from Git every minute, checks them, plays round robins headless in Docker (one internal
  network per match, team files read-only) and publishes standings, versions, checks,
  match logs and a live view on a read-only web page with a JSON API; `--final` plays one
  round robin with each team's final tag. Guide with Tailscale in `docs/league.md`.
- `./run.sh check`: the static checks of the league (Python 3.8 syntax, allowed imports).
- Reinforcement learning for sumo (`rl/`, `./run.sh train sumo`, `./run.sh export sumo`):
  batched Genesis environment that imports the physics of `sim/psr_sim`, PPO with a
  curriculum and self-play, optional EKF under sensor noise, export of the policy to one
  controller file run with numpy.
- Real robots: `psr_hero/hero_real_adapter.py`, `run_file.py --real` and `./run.sh real`
  run a controller file unchanged on HeRo robots of verlab/hero_common.
- Teaching guide: running the class league step by step (hand-in, configuration, Tailscale,
  final, calendar), reinforcement learning and the real robots in a course. Writing a
  controller: running your own file and the checks before a submission.
- The documentation site follows the repository it is built in, so a fork publishes its own
  copy on GitHub Pages.

### Fixed

- The ROS image builds again: `snapshots.ros.org` (the apt source of `ros:noetic`) answers
  403, so the build falls back to `packages.ros.org`.

### Changed

- Documentation figures show the outcome of each scenario: the sumo push-off and fall,
  a soccer goal, a capture-the-flag point, the `goto` goals as discs, and clean obstacle
  avoidance. The scoreboard and the referee's message are drawn on every frame.
- The README and the home page show the sumo, soccer and capture-the-flag GIFs side by side.
- README, docs home page and `CITATION.cff` cite the HeRo papers (LARS/SBR 2017 and
  Autonomous Robots 2023).
- The prebuilt GHCR images are private to the VeRLab organization; the docs and
  `run.sh` now say so and point everyone else to `./run.sh setup`.
  `tools/render_media.py` checks that the outcome happens in each recorded window.

## [1.0.0] - 2026-12-17

First public release.

### Added

- Genesis-based simulator of HeRo robots (`sim/psr_sim`): planar bodies with 3D
  contact, traction-limited differential drive, 8-beam lidar model.
- Five scenarios with referee and score: `avoid`, `goto`, `ctf` (capture the flag),
  `sumo` and `soccer`.
- Web view (top-down canvas on port 8765) with score, lidar rays, reset and
  click-to-move goals; it shows the simulator version.
- ROS 1 Noetic bridge (`psr_hero/hero_bridge.py`) with the topics of the real HeRo
  (`/hero_N/cmd_vel`, `/hero_N/odom`, `/hero_N/laser`, ...) and `/game/state`.
- Sensor noise model on odometry, lidar, ball and flag positions, with slowly
  drifting standard deviations published in the odometry covariance
  (`PSR_NOISE=0` turns it off).
- Worked examples for `avoid` and `goto`, simple baseline opponents for `sumo`,
  `soccer` and `ctf`, and student templates for every scenario.
- `run.sh` entry point (Docker CPU/GPU, native Genesis window, showcase mode,
  `--version`, `setup --pull` for the released images).
- Student kit (`tools/build_kit.sh`): slim simulator image, Genesis window, one
  folder per exercise.
- Unit tests without Genesis or ROS, end-to-end Docker test, documentation site,
  CI and release workflows publishing the kit and the images to GHCR.

[Unreleased]: https://github.com/verlab/hero_sim/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/verlab/hero_sim/releases/tag/v1.0.0
