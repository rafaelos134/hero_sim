# Real-robot sumo with hero_sim kit nodes

A hero_sim sumo controller is a plain kit node: it subscribes to `/hero_N/odom` and publishes `/hero_N/cmd_vel`.
This folder runs such a node, **unchanged**, on a real HeRo 2.0 (VeRLab), to show that the course's
state-machine controller works on the robot with very little glue.

![ring](figs/ring_real.png)

*The arena seen by the overhead camera: the projected sumo ring, the ring the experiment uses (red, radius
0.40 m) and the two robots at the start lines (hero_0 on the left, H4 on the right).*

## Set-up

| Piece | What it does |
|---|---|
| Overhead camera + tag tracker | A copy of VeRLab's HeRo ArUco web app ("si.local", not in this repository) detects the tag16h5 tag on each robot, gives its pose in table metres, holds the ring (centre, radius; drawn in red on its video) and draws the ring on the projector |
| `display_server.py`, `x11_fullscreen.py` | Full-screen page on the projector (DP-2) that draws whatever is POSTed to `/scene`; the tracker app sends it the ring |
| `sumo_bridge.py` | Replaces the simulator: publishes `/sumo/hero_R/odom` (the robot, camera pose fused with wheel odometry to hide the camera lag) and `/sumo/hero_O/odom` (the opponent's tag, or a virtual opponent) in the ring frame, scaled so the node always sees the kit's 0.40 m ring; forwards `/sumo/hero_R/cmd_vel` to `/hero_R/velocity_controller/cmd_vel` with speed limits; referee and safety (stops the robot when it leaves the ring, when the tag is lost, at the end of the round) |
| `run_sumo_real.sh` | Starts the bridge and one kit node in the ROS Noetic image, with ROS remappings only (the node file is not edited) |
| `sumo_ctl.sh` | `start`, `stop`, `reset`, `state` of the round |
| `record_round.sh` | Records a round: MP4 of the tracker's video, a rosbag of the round topics and the referee state as CSV |
| `sumo_state_machine.py` | The controller: a three-state machine (ALIGN, ATTACK, RECOVER), same interface as `sumo_template.py` |
| `sumo_push.py` | Push test: straight ahead at a fixed speed, no steering |

```bash
CTRL_ARGS="_v_attack:=1.0 _v_recover:=1.0" ./run_sumo_real.sh sumo_state_machine.py _opp_tag:=4 _v_max:=1.0 _round_time:=180
./record_round.sh round6_fsm_full 180       # or ./sumo_ctl.sh start, to run without recording
```

## The state machine

| State | Action | Leaves to |
|---|---|---|
| ALIGN | turn in place towards a point just behind the opponent (seen from the ring centre) | ATTACK when aligned |
| ATTACK | drive at that point; in contact (< 10 cm) aim at the opponent's centre and keep pushing | ALIGN if the aim is lost (never while in contact) |
| RECOVER | own centre farther than 0.30 m: turn to the centre and drive back | ALIGN inside 0.20 m |

## Results (hero_0 against a switched-off HeRo, H4)

| Round | Controller | Command | Length | H4 displacement | Files |
|---|---|---|---|---|---|
| 1 | state machine | 0.12 m/s | 40 s | none: contact reached, ALIGN/ATTACK chattering in contact | `figs/round1_*`, `logs/round1_*` |
| 2 | state machine, contact fix | 0.15 m/s | 40 s | none | `figs/round2_*`, `logs/round2_*` |
| 3 | straight push | 0.20 m/s | 4 s | none; the robot veers left at full command | `logs/round3_push*` |
| 4 | straight push | 0.20 m/s | 4 s | none; head-on contact, no motion | `videos/round4_push.mp4`, `figs/round4_*` |
| 5 | state machine | 1.0 m/s | ~110 s (robot dropped off Wi-Fi) | 6.6 cm | `videos/round5_fsm_full.mp4`, `logs/round5_*` |
| 6 | state machine | 1.0 m/s | 180 s | 12.8 cm (to 0.24 m from the centre) | `videos/round6_fsm_full.mp4`, `logs/round6_*` |

Not in the files above (short tests, not recorded): straight pushes at 0.40 m/s for 2 s (~1 mm), 1.0 m/s for 10 s
(~3.4 cm) and 1.0 m/s for 30 s (4.5 cm and 18 cm, depending on how straight the contact was).

What the tests show:
- **The pipeline works**: an unmodified kit node drives the real robot through the bridge, the referee stops it at
  the end of the round, and the robot stays in the ring.
- **Pushing is limited by traction, not speed.** The firmware caps `cmd_vel` near 0.20 m/s; under load the wheels
  turn at ~0.07 m/s (wheel odometry) while the robot hardly moves, i.e. they slip. The switched-off opponent resists
  through its servo gearboxes.
- While the wheels slip, the camera/odometry fusion places the robot too far ahead (wheel odometry counts the slip
  as motion); the camera pose alone lags ~1.6 s.

## Notes

- `sumo_bridge.py` reads the tracker at `http://127.0.0.1:8091` (`/api/state`, `/api/ring`); point `~app` at any
  copy of the HeRo ArUco app.
- The robots' firmware (custom v3.34) connects to a fixed ROS master address; the lab machine carries that address
  as a second IP on its Wi-Fi.
