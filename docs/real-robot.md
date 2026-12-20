# Real HeRo robots

A controller written for the simulator runs on the real HeRo without changes to the file.
The real robot is driven by [verlab/hero_common](https://github.com/verlab/hero_common):
each robot joins a Wi-Fi network and talks to a ROS master through `rosserial`, and a
camera above the arena localizes every robot by the AprilTag on its top.

!!! warning "Not yet tested on hardware"
    This page and `./run.sh real` follow the topics of `hero_common` (firmware and
    launch files); a test with the robots is under way. Report what does not match.

## What is different on the robot

The controller sees the same messages, but three names and the lidar differ:

| | Simulator | Real HeRo (`hero_common`) |
|---|---|---|
| velocity command | `/hero_N/cmd_vel` | `/hero_N/velocity_controller/cmd_vel` |
| pose in the arena | `/hero_N/odom` | `/hero_N/pose`: AprilTag pose fused with the wheel odometry (`hero_localization.launch`). The robot's own `/hero_N/odom` is wheel odometry that starts at zero when the robot is switched on |
| lidar | `/hero_N/laser`: 8 beams, π/4 apart, 25 Hz | `/hero_N/laser`: 16 values π/8 apart, about 5 Hz; only the even indices are measured, the odd ones are interpolated |
| referee | `/game/state`, ball and flags | none: someone has to watch the game |

Two pieces of `psr_hero` close the gap:

- `hero_real_adapter.py` republishes the 8 measured beams of each real scan as
  `/hero_N/laser8`, in the order and limits of the simulator;
- `run_file.py --real` starts the controller file with ROS remappings: `/hero_N/cmd_vel`
  → `/hero_N/velocity_controller/cmd_vel`, `/hero_N/odom` → `/hero_N/pose` and
  `/hero_N/laser` → `/hero_N/laser8`, for every robot id. The file itself is untouched.

## Run

On the ROS master of the arena (see the [hero_common](https://verlab.github.io/hero_common/)
guide), with the robots on:

```bash
roslaunch hero_bringup hero_bringup.launch         # rosserial: the robots' topics
roslaunch hero_ar_tracker hero_tracker.launch      # camera, AprilTags -> /hero_N/pose
```

The tracker's world frame is the arena frame of the controller: place it so that its
origin and axes match the scenario (the centre of the sumo ring, the centre of the field).

Then, from any computer on the same network with hero_sim:

```bash
export ROS_MASTER_URI=http://<master-ip>:11311
export ROS_IP=<this computer's ip>
./run.sh real final-project/sumo.py _robot:=0 _opponent:=1
```

`./run.sh real` starts the adapter and the controller in the ROS container with the host
network, so the master and the robots reach its nodes. A second team's file, for the
opponent, starts the same way in another terminal with its own parameters
(`_robot:=1 _opponent:=0`).

Without hero_sim on that computer, the same works with the two scripts of
`ros_ws/src/psr_hero/scripts/` in a Noetic workspace:

```bash
rosrun psr_hero hero_real_adapter.py _robots:="[0, 1]"
rosrun psr_hero run_file.py --real sumo.py _robot:=0 _opponent:=1
```

## Before the first test

- Drive one robot with `roslaunch hero_bringup hero_teleop.launch id:=0` and check that
  `/hero_0/pose` follows it in the arena frame (`rostopic echo /hero_0/pose`).
- Compare `/hero_0/laser8` with an object at a known distance; the infrared sensors of the
  real robot do not have the same range curve as the simulated lidar.
- The simulator's noise model ([Sensor noise](noise-model.md)) is a rough stand-in for
  the real sensors; a controller that only works with `PSR_NOISE=0` will not work here.
