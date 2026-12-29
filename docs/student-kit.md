# Student kit

The student kit is a zip that students unpack and run without cloning the repository. It
contains a slim simulator image with the Genesis 3D window, a minimal ROS image with the
bridge baked in, and one folder per exercise with the template, a README and, for the
games, the baseline opponent. The worked examples of `avoid` and `goto` are left out.

**Download:** every [release](https://github.com/verlab/hero_sim/releases) has
`hero_sim-kit-v<version>.zip` attached.

## Content

```
hero_sim-kit/
├── run.sh                 build | run | sim | shell | logs | down | version
├── README.md              installation and usage (Linux, Windows/WSL2, macOS)
├── VERSION
├── docker/                slim simulator image (cpu or gpu) and minimal ROS image
├── sim/                   the simulator, without the web view
├── ros/psr_hero/          the bridge and psr_hero.utils (copied into the ROS image)
└── exercises/
    ├── package.xml        ROS package psr_exercises
    ├── launch/            one launch file per scenario (bridge + student nodes)
    ├── avoid/   avoid.py   README.md
    ├── goto/    goto.py    README.md
    ├── sumo/    sumo.py    sumo_baseline.py    README.md
    ├── soccer/  soccer.py  soccer_baseline.py  README.md
    └── ctf/     ctf.py     ctf_baseline.py     README.md
```

## Usage

```bash
unzip hero_sim-kit-v1.0.0.zip && cd hero_sim-kit
./run.sh build                     # once: CPU images (./run.sh build gpu for NVIDIA)
./run.sh run avoid                 # opens the Genesis window and runs exercises/avoid/avoid.py
./run.sh run sumo robot1:=sumo_baseline.py
./run.sh run soccer red:=soccer_baseline.py
./run.sh run ctf red:=ctf_baseline.py
./run.sh check exercises/sumo/sumo.py   # the rules of the league, before pushing (needs python3)
```

The simulator stays open between runs: students stop their node with `Ctrl-C`, edit the
file and run again. Running another scenario replaces the simulator automatically.
The kit's README (shipped inside the zip) covers installation on each system, the robot
interface and troubleshooting.

## Differences from the full repository

| | Full repository (`./run.sh`) | Student kit (`./run.sh` of the kit) |
|---|---|---|
| view | browser (web view on port 8765) | Genesis 3D window (X11 / WSLg; native on macOS) |
| simulator image | `hero-sim-sim` | `hero-sim-kit-sim`, built from the same Dockerfile |
| ROS image | full `ros:noetic-ros-base` with build tools, rqt | minimal Ubuntu 20.04 + rospy (~270 MB download) |
| student code | `ros_ws/src/psr_hero/scripts/*_template.py` | `exercises/<scenario>/<scenario>.py` |
| ready-made nodes | examples and baselines | baselines only |
| robots in `avoid`, `goto` | 1 or 2 | 1 |

## Slim simulator image

`genesis-world` declares many dependencies that the HeRo scenarios never use (mesh
processing, video, plotting). The image installs it with `--no-deps`, adds only what the
simulator needs (`docker/sim-requirements.txt`) and serves empty placeholder modules for the
rest (`docker/psr_slim_stubs.py`, loaded through a `.pth` file). Anything that would call
into a missing package raises a clear error. The GPU flavour also drops cuSOLVER and the
cuDNN kernels. Result on x86-64: ~480 MB download for CPU, ~2.9 GB for GPU.

## Building the kit

```bash
tools/build_kit.sh
# kit: dist/hero_sim-kit
# zip: dist/hero_sim-kit-v1.0.0.zip
```

The script copies `kit/`, the simulator without its web view, the bridge, the templates
(renamed `<scenario>.py`, with the kit's run command in the docstring) and the baselines.
The release workflow runs it on every `v*` tag and attaches the zip to the GitHub release.

## Tested platforms

| Platform | Status |
|---|---|
| Linux x86-64, CPU and NVIDIA GPU (Docker Engine, X11) | tested |
| macOS on Apple Silicon (native simulator, ROS in Docker Desktop) | tested |
| Windows 11 with WSL2 + WSLg | expected to work; not covered by CI |
