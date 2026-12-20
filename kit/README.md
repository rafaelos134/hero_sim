# hero_sim student kit

Environment for the ROS and navigation exercises with the
[HeRo](https://github.com/verlab/hero_common) robot. Physics and the 3D window use the
[Genesis](https://genesis-world.readthedocs.io/) simulator. Your code runs in
**ROS 1 Noetic** (Python) and uses the same topics as the real robot.

```
 ┌─────────── simulator ────────────┐        ┌─────────────── ROS ───────────────┐
 │ Genesis: physics + 3D window     │  TCP   │ hero_bridge  ◄──►  your code      │
 │ scenario and referee (score)     │◄──────►│ /hero_N/odom, /hero_N/laser,      │
 └──────────────────────────────────┘        │ /hero_N/cmd_vel, ...              │
                                             └───────────────────────────────────┘
```

Full documentation: <https://verlab.github.io/hero_sim/>.

## Exercises

| Folder | Robots | Task |
|---|---|---|
| [`exercises/avoid`](exercises/avoid/README.md) | 1 | drive around the arena without collisions, using only the lidar |
| [`exercises/goto`](exercises/goto/README.md) | 1 | navigate from goal to goal with the odometry |
| [`exercises/sumo`](exercises/sumo/README.md) | 2 | push the opponent out of the ring |
| [`exercises/soccer`](exercises/soccer/README.md) | 6 | soccer, three against three: one node drives the three robots of a team |
| [`exercises/ctf`](exercises/ctf/README.md) | 4 or 2 | capture the flag, two against two, with an attacker and a defender |

Each folder has a Python file with the structure ready (publisher, control loop) and two
steps to complete, marked in the code:

- **TODO 1 (ROS):** create the subscribers and store the messages;
- **TODO 2 (control):** turn the sensor data into a velocity command.

The game folders (`sumo`, `soccer`, `ctf`) also contain a `*_baseline.py`: a deliberately
simple opponent to test your code against.

## Requirements

| System | What to install |
|---|---|
| **Linux** (Ubuntu 20.04 or newer) | [Docker Engine](https://docs.docker.com/engine/install/). Use Docker Engine, not Docker Desktop: the simulator window uses the host X server. |
| **Windows 10/11** | WSL2 with Ubuntu (`wsl --install` in PowerShell as administrator) and Docker Desktop with WSL integration enabled, or Docker Engine installed inside the WSL Ubuntu. Run every command **in the Ubuntu (WSL2) terminal**, with the kit inside the Linux file system (for example `~/hero_sim-kit`, not `/mnt/c/...`). The window appears through WSLg. |
| **macOS** (Intel or Apple Silicon) | [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/) and Python 3.12 (`brew install python@3.12`). On macOS the simulator runs directly on the machine, in its own Python environment (`.venv`), because Docker on the Mac cannot open OpenGL windows. ROS runs in Docker as everywhere else. |

Download and disk size of the images (measured on an x86-64 PC):

| Part | Download | On disk |
|---|---|---|
| ROS image (`hero-sim-kit-ros`) | ~270 MB | ~0.9 GB |
| simulator image, CPU (`hero-sim-kit-sim:cpu`) | ~480 MB | ~1.6 GB |
| simulator image, GPU (`hero-sim-kit-sim:gpu`) | ~2.9 GB | ~5.3 GB |

Only one of the simulator images (CPU or GPU) is needed. At least 8 GB of RAM is
recommended; on Windows, WSL2 uses part of it.

## Installation (once)

Unzip the kit, open a terminal in its folder and choose the simulator flavour:

```bash
cd hero_sim-kit
./run.sh build          # CPU version: works on any machine (recommended)
./run.sh build gpu      # GPU version: Linux/WSL2 with an NVIDIA card only (see below)
```

The command downloads the dependencies and builds the images; the first time takes 5 to
15 minutes depending on the connection. Both builds can coexist: `./run.sh run <scenario> --cpu`
or `--gpu` chooses which one to use (the default is the last one built).

**CPU or GPU?** The scenarios have few bodies and run well on the CPU. The GPU version uses
CUDA for the physics and the NVIDIA OpenGL driver for the window. It needs the NVIDIA driver
(525 or newer) and the
[NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html).
Without an NVIDIA GPU, use the CPU version. On Linux with Intel or AMD graphics, the CPU
version can draw the window on the graphics card (through `/dev/dri`); otherwise it is drawn
in software.

## Usage

```bash
./run.sh run avoid
```

The command opens the simulator window (the first start of each scenario takes about 30 s)
and runs your code from `exercises/avoid/avoid.py`. The messages of your nodes appear in the
terminal.

The work cycle is:

1. edit the exercise file in your editor, on your machine (the `exercises/` folder is
   mounted inside the container, so there is nothing to copy or rebuild);
2. run `./run.sh run <scenario>`;
3. stop with `Ctrl-C`, change the code and run again. **The simulator stays open** between
   runs, so the restart is immediate.

Commands:

| Command | Purpose |
|---|---|
| `./run.sh run <scenario> [-n N] [args]` | open the simulator (if needed) and run your code |
| `./run.sh sim <scenario> [-n N]` | only open the simulator |
| `./run.sh shell` | a terminal in the running ROS container (`rostopic`, `rosnode`, ...) |
| `./run.sh logs` | simulator messages |
| `./run.sh check <folder or file>` | check your files against the league rules before you push (needs `python3`) |
| `./run.sh down` | close everything |
| `./run.sh version` | version of the kit |

Closing the simulator window stops the simulator; the next `./run.sh run` opens a new one.
Running another scenario (or another number of robots) replaces the simulator automatically.

Examples:

```bash
./run.sh run goto script:=goto_v2.py             # another version of goto (goto/goto_v2.py)
./run.sh run sumo robot1:=none                   # only hero_0, driven by your code
./run.sh run sumo robot1:=sumo_baseline.py       # your robot against the baseline
./run.sh run soccer red:=soccer_baseline.py      # your blue team against the baseline
./run.sh run ctf red:=ctf_baseline.py            # capture the flag against the baseline
./run.sh run ctf -n 2                            # capture the flag, one against one
```

To try a new version without losing the previous one, copy the file inside the same folder
(for example `cp exercises/sumo/sumo.py exercises/sumo/sumo_v2.py`) and pass its name in the
argument of the corresponding side. The argument names of each scenario are in the README of
its folder.

### Inspecting the topics

With a scenario running, open another terminal:

```bash
./run.sh shell
rostopic list
rostopic echo /hero_0/laser
rostopic hz /hero_0/odom
rosmsg show sensor_msgs/LaserScan
```

## Robot interface

The topics follow the real HeRo. `N` is the robot number (`hero_0`, `hero_1`, ...).

| Topic | Type | Content |
|---|---|---|
| `/hero_N/cmd_vel` | `geometry_msgs/Twist` | **what you publish**: `linear.x` (m/s) and `angular.z` (rad/s) |
| `/hero_N/odom` | `nav_msgs/Odometry` | pose (x, y, orientation) in the `world` frame and velocities |
| `/hero_N/laser` | `sensor_msgs/LaserScan` | 8-beam lidar, range 0.037 to 0.5 m |
| `/hero_N/goal` | `geometry_msgs/PointStamped` | current goal (`goto` only) |
| `/ball/odom` | `nav_msgs/Odometry` | ball position and velocity (`soccer` only) |
| `/flag/blue`, `/flag/red` | `geometry_msgs/PointStamped` | flag positions (`ctf` only) |
| `/hero_N/has_flag` | `std_msgs/Bool` | robot N carries the enemy flag (`ctf` only) |
| `/game/state` | `std_msgs/String` | JSON with the score and the round time |

Topics are published at 25 Hz. Robot limits: `|linear.x| ≤ 0.2 m/s` and
`|angular.z| ≤ 4 rad/s` (larger values are clipped). Without a command for 0.5 s the robot
stops, as with the real firmware.

**Lidar.** Beam `k` (0 to 7) points at the angle `-π + k·π/4` from the robot heading,
counter-clockwise:

```
                front
                  4
           5      ▲      3
   left    6   (robot)   2   right
           7             1
                  0
                 back
```

A beam that hits nothing reads 0.5 m. Distances are measured from the robot centre, so a
robot touching a wall reads about 0.037 m. The lidar sees walls, obstacles, other robots and
the ball.

**Sensor noise.** Odometry, lidar, ball and flag positions have zero-mean Gaussian noise, as
on a real robot. The standard deviation changes slowly over time (over a few seconds),
independently for each robot and each sensor:

| Measurement | Standard deviation (varies between) | Largest error |
|---|---|---|
| position in `/hero_N/odom` (x and y) | 1 and 5 cm | 15 cm |
| orientation in `/hero_N/odom` | 1° and 5° | 15° |
| velocities in `/hero_N/odom` | 0.5 and 2 cm/s; 0.02 and 0.1 rad/s | 3 standard deviations |
| each beam of `/hero_N/laser` | 2 and 8 mm | 2.4 cm |
| position and velocity in `/ball/odom` | 0.5 and 2 cm; 0.5 and 2 cm/s | 6 cm; 6 cm/s |
| position in `/flag/blue` and `/flag/red` | 0.5 and 2 cm | 6 cm |

A beam that hits nothing still reads exactly 0.5 m. The current variance of each measurement
is in the diagonals of `pose.covariance` (x, y and orientation at indices 0, 7 and 35) and
`twist.covariance` of each `Odometry`, and can be used for filtering (moving average, Kalman
filter). To test without noise, use `PSR_NOISE=0 ./run.sh run <scenario>`.

**Ball.** The soccer ball weighs 23 g and has half the rolling friction of a golf ball: after
a push it rolls about twice as far.

**Helper functions** (`from psr_hero.utils import ...`):

| Name | Purpose |
|---|---|
| `V_MAX`, `W_MAX` | speed limits (0.2 m/s and 4 rad/s) |
| `pose_from_odom(msg)` | returns `(x, y, yaw)` of an `Odometry` message |
| `wrap_angle(a)` | wraps an angle to `[-π, π)` |
| `clamp(x, lo, hi)` | limits `x` to `[lo, hi]` |
| `beam_angle(k)` | angle (rad) of lidar beam `k` |
| `yaw_from_quaternion(q)` | orientation about z of a `Quaternion` |

The ROS container also has `numpy`.

## Troubleshooting

| Symptom | What to do |
|---|---|
| `DISPLAY is not set` | run the command in a terminal of the graphical session. On Windows, in the Ubuntu (WSL2) terminal. Over SSH the window cannot open. |
| `cannot open display` / no window (Linux) | run `xhost +local:` and try again. Check that you use Docker Engine, not Docker Desktop. |
| the simulator closes right after opening | `./run.sh logs` shows the error. For the GPU version, test the toolkit with `docker run --rm --gpus all ubuntu nvidia-smi`. |
| the window is slow | software rendering (no accessible graphics card) is heavier. Close other programs, or use the GPU version with an NVIDIA card. |
| `waiting for odometry (TODO 1)` in the terminal | the TODO 1 subscribers are missing or use a wrong topic name. |
| the robot does not move | check that `compute_command` returns non-zero values and that the topic is `/hero_<robot>/cmd_vel`. |
| `Permission denied` when running `./run.sh` | `chmod +x run.sh` (a zip extracted on Windows loses the permission). |

## Credits and license

Code under the MIT license (`LICENSE`). The HeRo 3D models come from
[hero_common](https://github.com/verlab/hero_common) (VeRLab/UFMG, CC BY-NC-SA 4.0,
non-commercial use only); see `NOTICE.md`.
