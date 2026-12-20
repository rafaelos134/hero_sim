# Reinforcement learning

A controller does not have to be written by hand. `rl/` trains a sumo policy with PPO and
exports it as an ordinary controller file: one `.py` with the network weights inside, run
with `numpy`. That file passes the league check, plays with `./run.sh demo` like any other
file, and runs on the real robot (see [Real HeRo robots](real-robot.md)).

```text
./run.sh train sumo ...          rl/train_sumo.py: thousands of rings in parallel (Genesis)
        |                        rl/runs/<name>/model.pt, best.pt, log.csv
./run.sh export sumo ...         rl/export_sumo.py: actor network -> one .py file
        |
./run.sh demo sumo sumo_rl.py    the simulator, ROS, the referee, the noise: as in the league
```

## Why a separate training environment

The simulator runs one game in real time, which is right for ROS but far too slow for
reinforcement learning, which needs millions of decisions. `rl/sumo_env.py` builds the
same arena as one Genesis scene with many rings side by side (`--envs`, 2048 by default)
and steps them together on the GPU. It does not copy the physics: the robot model, mass,
friction, velocity gains and force limits are imported from `sim/psr_sim/world.py`, and
the ring radius and round time from `sim/psr_sim/scenarios/sumo.py`. The only
simplification is that the fall from the raised ring is not simulated: a round ends when
a robot's centre leaves the ring, which is the referee's rule.

The policy acts at 20 Hz, like the nodes. Its observation is written in the robot's own
frame (`rl/sumo_obs.py`), so the same file plays as `hero_0` or `hero_1`.

## Train

Training needs an NVIDIA GPU and the GPU image:

```bash
./run.sh setup --gpu
./run.sh train sumo --phase 1 --iters 150 --name p1
```

```text
it  150    9.8M   108k/s ep   862 win 100.0% lose  0.0% draw  0.0% len  3.83s ...
done in 1.5 min; saved in rl/runs/p1
```

(Phase 1 on an RTX 5070 Ti: 9.8 million decisions in 1.5 minutes.) Without the GPU image,
`./run.sh train` runs on the CPU, which is only good for checking that everything works
(`--envs 64 --iters 2`).

!!! note "RTX 50 series"
    The GPU image installs PyTorch for CUDA 12.6, which has no kernels for the RTX 50
    series (Blackwell). On those cards, run `rl/train_sumo.py` in a Python environment with
    a PyTorch build for CUDA 12.8 or newer, plus the simulator requirements
    (`docker/sim-requirements.txt`, as in `./run.sh native`).

A curriculum in phases works better than training against everything at once. Each phase
starts from the previous one with `--init`:

| Phase | Opponent during training | Command |
|---|---|---|
| 1 | standing still | `./run.sh train sumo --phase 1 --iters 500 --name p1` |
| 2 | scripted opponents with gains drawn per round (`rl/opponents.py`) | `./run.sh train sumo --phase 2 --iters 800 --name p2 --init rl/runs/p1/model.pt` |
| 3 | self-play: frozen copies of the policy, plus the scripts | `./run.sh train sumo --phase 3 --iters 1500 --name p3 --init rl/runs/p2/model.pt` |
| + noise | phase 3 with noisy sensors and the filter (below) | add `--fusion` |

Each run writes `rl/runs/<name>/`: `model.pt` (last iteration), `best.pt` (best win rate
against the scripted opponents), `log.csv` (win, loss and draw rates per opponent, PPO
statistics) and `config.json`. `python rl/train_sumo.py --help` lists the options (reward
shaping, number of rings, entropy, ...).

### Sensor noise

The simulator adds noise to the odometry and the lidar by default, and the league plays
with it. A policy trained on exact positions misjudges the edge of the ring under noise.
`--fusion` trains with noisy sensors and an extended Kalman filter over both robots
(`rl/sumo_fusion.py`): it corrects the odometry with the lidar beams that hit the opponent
and with the known start poses of each round. The policy learns on the filtered estimate,
and the exported file carries the same filter.

## Export and run

```bash
./run.sh export sumo rl/runs/p1/best.pt sumo_rl.py            # or --fusion for a --fusion run
./run.sh check sumo_rl.py
./run.sh demo sumo sumo_rl.py robot1:=none                     # against a robot standing still
./run.sh demo sumo sumo_rl.py                                  # against the baseline
```

Paths are relative to the current folder, which must contain them (the command runs in a
container that sees only this folder and the repository).

The exported file follows `sumo_template.py`: same class, parameters (`~robot`,
`~opponent`) and topics. The actor network (12 inputs, two hidden layers of 64, 2 outputs)
and the normalization of the observation are stored in the file as base64 text, about
35 kB, and evaluated with `numpy`; the critic is not needed to act. The file runs in the
ROS container (Python 3.8, numpy 1.17) without PyTorch, so it uses a fraction of one CPU
core even on an old laptop.

## Other games

Only sumo has a training pipeline in this repository. The same recipe (a batched copy of
the arena that imports the physics from `sim/psr_sim`, PPO, export of the actor to one
file) applies to soccer and capture the flag; their reward design and opponents are the
hard part.
