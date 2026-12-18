# hero_sim

**hero_sim** simulates the [HeRo](https://github.com/verlab/hero_common) swarm robot
for teaching ROS and mobile robot navigation. Physics runs in
[Genesis](https://genesis-world.readthedocs.io/), control runs in ROS 1 Noetic
(Python), and one script starts everything in Docker on Linux, macOS and Windows
(WSL2), with or without a GPU.

<div class="grid3" markdown>
![Sumo: one robot pushes the other off the raised ring](assets/media/sumo.gif){ .shot }
![Robot soccer: the blue baseline scores against a standing red team](assets/media/soccer.gif){ .shot }
![Capture the flag: the blue attacker brings the red flag home](assets/media/ctf.gif){ .shot }
</div>

## Features

- **Same interface as the real robot.** Controllers publish `/hero_N/cmd_vel` and read
  `/hero_N/odom` and the 8-beam `/hero_N/laser`, as on the HeRo.
- **Five scenarios with a referee**: obstacle avoidance, goal-to-goal navigation, sumo,
  robot soccer and capture the flag, from one robot to six.
- **Realistic sensors.** The lidar is ray-cast against walls, obstacles, robots and the
  ball; odometry and lidar carry noise whose standard deviation drifts over time.
- **Ready for class.** Student templates with two marked steps (ROS subscribers, control
  law), worked examples for the first exercises and simple baseline opponents for the
  games.
- **Runs anywhere.** Docker images for amd64 and arm64, CPU or NVIDIA GPU, a browser
  view on port 8765, and a native mode with the Genesis 3D window.
- **Student kit.** A zip with a slim simulator image and one folder per exercise, built
  by CI on every release.

## Quick start

```bash
git clone https://github.com/verlab/hero_sim.git
cd hero_sim
./run.sh setup            # build the images (first time: a few minutes)
./run.sh demo avoid       # opens http://localhost:8765
```

Continue with [Getting started](getting-started.md), then
[Writing a controller](writing-a-controller.md).

## How it fits together

![Architecture](assets/architecture.svg)

The simulator container steps the physics, runs the referee and the lidar model, and
streams the state over TCP. The ROS container runs `roscore` and the bridge, which
publishes the robot topics and adds sensor noise. Your nodes talk only to ROS. See
[Simulator architecture](architecture.md).

## License and credits

Code: [MIT](https://github.com/verlab/hero_sim/blob/main/LICENSE). HeRo meshes:
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), from
[verlab/hero_common](https://github.com/verlab/hero_common), for non-commercial use
only ([NOTICE.md](https://github.com/verlab/hero_sim/blob/main/NOTICE.md)).
Developed at [VeRLab](https://www.verlab.dcc.ufmg.br/), DCC/UFMG. To cite the
software, use [CITATION.cff](https://github.com/verlab/hero_sim/blob/main/CITATION.cff).

## Citing HeRo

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
