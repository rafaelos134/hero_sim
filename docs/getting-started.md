# Getting started

hero_sim needs only [Docker](https://docs.docker.com/get-docker/). The simulator and
ROS each run in a container; the browser shows a top-down view of the arena on
<http://localhost:8765>.

## Install Docker

=== "Linux"

    Install [Docker Engine](https://docs.docker.com/engine/install/) and the Compose
    plugin, then let your user run Docker without `sudo`:

    ```bash
    sudo usermod -aG docker $USER   # log out and in again
    docker run --rm hello-world
    ```

    Ubuntu 20.04 or newer, Debian, Fedora and Arch all work. Both amd64 and arm64
    hosts are supported.

=== "macOS (Intel or Apple Silicon)"

    Install [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/)
    and start it. The images are built for the native architecture (arm64 on Apple
    Silicon), so do not force `--platform`.

    Give Docker Desktop at least 4 CPUs and 6 GB of memory (Settings → Resources).

=== "Windows (WSL2)"

    1. In PowerShell as administrator: `wsl --install` (installs Ubuntu), then reboot.
    2. Install [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/)
       and enable *Settings → Resources → WSL integration* for Ubuntu.
    3. Open the **Ubuntu** terminal and work there, with the repository inside the Linux
       file system (for example `~/hero_sim`, not `/mnt/c/...`).

    The browser on Windows reaches the web view at <http://localhost:8765>.

## Build or pull the images

```bash
git clone https://github.com/verlab/hero_sim.git
cd hero_sim
./run.sh setup
```

`setup` builds two images:

| Image | Content | Size on disk |
|---|---|---|
| `hero-sim-sim:cpu` | Python 3.12, PyTorch (CPU), Genesis, the simulator dependencies | ~1.6 GB |
| `hero-sim-ros:latest` | ROS 1 Noetic, rospy, rqt tools | ~2.8 GB |

The first build takes a few minutes.

!!! note "Prebuilt images (VeRLab members only)"
    The release images on the GitHub Container Registry
    (`ghcr.io/verlab/hero_sim-sim` and `ghcr.io/verlab/hero_sim-ros`, amd64 and arm64)
    are private to the VeRLab organization. Members can log in with
    `docker login ghcr.io` and use `./run.sh setup --pull` instead of building.
    Everyone else builds the images locally with `./run.sh setup`.

The simulator code itself (`sim/`) and the ROS workspace (`ros_ws/`) are mounted into
the containers, so editing them needs no rebuild.

## Run a demo

```bash
./run.sh demo avoid          # one robot avoiding obstacles with the worked example
./run.sh demo goto -n 2      # two robots, goal to goal
./run.sh demo soccer         # baseline against baseline
```

`demo` starts both containers, waits for the simulator, opens the browser and runs the
demo nodes in the foreground. `Ctrl-C` stops the nodes; `./run.sh down` stops the
containers. The first start compiles the Genesis kernels (15 to 40 s); a Docker volume
keeps the cache, so later starts are faster.

![Web view of the goto scenario](assets/media/web-goto.gif){ .shot }

The web view shows the arena, the robots with their lidar rays (red when a beam hits
something), the score and the referee messages. **Reset** restarts the scenario; in
`goto`, clicking or dragging on the map moves the goal of the nearest robot.

## Day-to-day commands

| Command | Purpose |
|---|---|
| `./run.sh up <scenario> [-n N]` | start the simulator, `roscore` and the bridge only |
| `./run.sh launch <scenario> [args]` | run a launch file, e.g. `./run.sh launch sumo robot0:=template` |
| `./run.sh node <script.py> [args]` | run one node, e.g. `./run.sh node goto_template.py _robot:=0` |
| `./run.sh demo <scenario> <file.py>` | your controller file against the baseline, e.g. `./run.sh demo sumo my_sumo.py`; the other side with `robot1:=other.py` (`sumo`) or `red:=other.py` (`ctf`, `soccer`) |
| `./run.sh check <folder or file>` | check controller files against the [league](league.md) rules |
| `./run.sh shell` | a shell in the ROS container: `rostopic list`, `rostopic echo /hero_0/laser`, `rqt_graph` |
| `./run.sh logs` | follow the logs of both containers |
| `./run.sh down` | stop everything |
| `./run.sh --version` | print the version |

Options: `-n N` number of robots, `--port P` web view port (default 8765),
`--no-open` do not open the browser, `--gpu` NVIDIA GPU. `PSR_NOISE=0` before a
command turns the sensor noise off.

## GPU or CPU

The scenarios have few bodies and run in real time on any recent CPU; the
simulator is paced to real time and uses a fraction of one core. A GPU only helps
with many robots or when running faster than real time.

```bash
./run.sh setup --gpu
./run.sh demo soccer --gpu
```

`--gpu` needs a Linux host with an NVIDIA GPU, a recent driver (525 or newer) and the
[NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html).
Docker Desktop on macOS and Windows does not pass the GPU to containers; use the CPU
images there.

## Native simulator with the Genesis 3D window

Inside Docker there is no 3D window, only the web view. To see the robots in 3D, run
the simulator on the host (Python 3.10 to 3.13) and keep ROS in Docker:

```bash
./run.sh native soccer --viewer     # terminal 1: creates .venv on the first run
./run.sh ros                        # terminal 2: ROS container connected to the host simulator
./run.sh launch soccer              # terminal 2
```

On macOS, `native` is also the way to use the Metal backend (`--gpu`). The
[student kit](student-kit.md) wraps this mode for students.

## Troubleshooting

| Symptom | What to do |
|---|---|
| `Docker is installed but not running` | start Docker Desktop (or the `docker` service) |
| the web view says *no connection to the simulator* | the simulator is still starting; check `./run.sh logs` |
| the robot does not move | `./run.sh shell`, then `rostopic echo /hero_0/cmd_vel`; commands older than 0.5 s are ignored |
| `rosrun` cannot find a script | `chmod +x ros_ws/src/psr_hero/scripts/*.py` |
| port 8765 is in use | `./run.sh up avoid --port 8100` |
| `the input device is not a TTY` | update to the current `run.sh`; it drops the TTY when stdin is not a terminal |
| wrong image architecture | do not force `--platform`; Docker picks the host architecture |
