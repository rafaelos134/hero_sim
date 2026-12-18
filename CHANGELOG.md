# Changelog

All notable changes to this project are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
The version lives in `sim/psr_sim/__init__.py` (`__version__`).

## [Unreleased]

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
