# Writing a controller

Every scenario has a template in `ros_ws/src/psr_hero/scripts/<scenario>_template.py`.
A template is a complete ROS node that runs without errors and keeps the robot still:
the publisher, the main loop and the parameters are in place, and two steps are left,
marked in the code:

- **TODO 1 (ROS):** subscribe to the topics and store the latest messages;
- **TODO 2 (control):** turn the stored data into a velocity command.

This page walks through `goto_template.py`; the other templates follow the same shape.

## 1. Start the simulator

```bash
./run.sh up goto
```

This starts the simulator, `roscore` and the bridge, and opens the web view. In a second
terminal, look at what the robot publishes:

```bash
./run.sh shell
rostopic list
rostopic echo -n 1 /hero_0/goal
rostopic hz /hero_0/odom          # about 25 Hz
```

## 2. Run the template as it is

```bash
./run.sh node goto_template.py
```

The node starts and warns `waiting for pose and goal (TODO 1)` every two seconds: it has
no subscribers yet. Stop it with `Ctrl-C`.

The scripts folder is mounted into the container, so you edit the file on your machine
with any editor and run it again; nothing needs to be rebuilt.

## 3. TODO 1: subscribers

The template already stores the robot id (`~robot` parameter) and creates the publisher:

```python
self.pub = rospy.Publisher("/hero_%d/cmd_vel" % self.robot, Twist, queue_size=1)
```

Add the two subscribers in `__init__` and fill in the callbacks:

```python
rospy.Subscriber("/hero_%d/odom" % self.robot, Odometry, self.on_odom, queue_size=1)
rospy.Subscriber("/hero_%d/goal" % self.robot, PointStamped, self.on_goal, queue_size=1)

def on_odom(self, msg):
    self.pose = pose_from_odom(msg)          # (x, y, yaw)

def on_goal(self, msg):
    self.goal = (msg.point.x, msg.point.y)
```

`queue_size=1` keeps only the newest message: a controller wants the current state, not
a backlog. Run the node again; the warning disappears and the robot still does not move,
because `compute_command` returns `(0, 0)`.

## 4. TODO 2: the control law

`compute_command(pose, goal)` receives plain Python values and returns
`(linear_x, angular_z)`. A proportional controller on the heading error is a good start.
With the robot at \((x, y, \theta)\) and the goal at \((x_g, y_g)\):

\[
\rho = \sqrt{(x_g - x)^2 + (y_g - y)^2}, \qquad
\alpha = \operatorname{wrap}\!\left(\operatorname{atan2}(y_g - y,\, x_g - x) - \theta\right)
\]

\[
v = \min(k_\rho\, \rho,\; v_{\max})\, \max(0, \cos\alpha), \qquad
\omega = \operatorname{clamp}(k_\alpha\, \alpha,\; -\omega_{\max},\, \omega_{\max})
\]

The \(\cos\alpha\) factor makes the robot turn in place when the goal is behind it and
drive forward only when it roughly faces the goal.

```python
def compute_command(self, pose, goal):
    x, y, yaw = pose
    dx, dy = goal[0] - x, goal[1] - y
    alpha = wrap_angle(math.atan2(dy, dx) - yaw)
    v = min(0.8 * math.hypot(dx, dy), 0.15) * max(0.0, math.cos(alpha))
    w = clamp(3.0 * alpha, -W_MAX, W_MAX)
    return v, w
```

Run it and watch the score (`Goals reached`) grow in the web view. Drag the goal with the
mouse to test how the robot reacts.

## 5. Tune and compare

- Raise \(k_\alpha\) and watch the heading oscillate; lower it and watch the path curve.
- Turn the noise off (`PSR_NOISE=0 ./run.sh up goto`) and compare the time per goal in
  `/game/state` (`last_goal_time`).
- Run two robots (`./run.sh up goto -n 2`, then `./run.sh launch goto mode:=template robots:=2`).

`goto_example.py` is the worked solution of this exercise and `avoid_example.py` the one
of the obstacle-avoidance exercise; read them after trying.

## Test without ROS

Because the control law is a pure method, it can be checked quickly without ROS and
faster than real time (needs Genesis, e.g. the `.venv` of `./run.sh native`):

```bash
.venv/bin/python tests/headless.py goto --seconds 120
.venv/bin/python tests/headless.py sumo --sumo0 sumo_template --sumo1 sumo_baseline
```

## The game scenarios

| Template | Parameters (set by the launch file) | Inputs of the control method |
|---|---|---|
| `sumo_template.py` | `~robot`, `~opponent` | own pose, opponent pose, own speed, time |
| `soccer_template.py` | `~team` (`blue` or `red`) | poses of all six robots, ball position; returns three commands |
| `ctf_template.py` | `~robot`, `~team`, `~role` (`attacker`/`defender`), `~opponents` | own pose, opponent poses, both flags, whether you carry the enemy flag |

Play them against the baselines:

```bash
./run.sh up sumo
./run.sh launch sumo robot0:=template robot1:=baseline

./run.sh up soccer
./run.sh launch soccer blue:=template red:=baseline

./run.sh up ctf
./run.sh launch ctf blue:=template red:=baseline
```

To keep several versions, copy the template (for example to `sumo_v2.py`, with
`chmod +x`) and run it by name with `./run.sh node sumo_v2.py _robot:=0 _opponent:=1`,
while the other side runs from another terminal.

## Run your own file

A controller file can live anywhere (for example in your team's repository). `demo` starts
the scenario and runs it on the first side, against the baseline:

```bash
./run.sh demo sumo my_project/sumo.py                         # you are hero_0
./run.sh demo soccer my_project/soccer.py red:=old/soccer.py   # against another file
./run.sh demo ctf my_project/ctf.py red:=none                  # alone on the field
```

The file runs with the node name and the parameters of the launch file, so the same file
works in the league and on the robot.

## Before you submit

The [league](league.md) accepts a file only if it passes the same checks as:

```bash
./run.sh check my_project/        # sumo.py, ctf.py, soccer.py
```

- Python 3.8 syntax (the version of ROS Noetic);
- imports from the standard library, `numpy`, `rospy`, the ROS message packages and
  `psr_hero` only;
- no `subprocess`, `socket`, `multiprocessing`, `ctypes`, `os.system` or `exec`/`eval`.

A learned policy follows the same rules: [Reinforcement learning](reinforcement-learning.md)
exports it as one numpy file. To run the file on the real robots, see
[Real HeRo robots](real-robot.md).

## Good habits

- Keep ROS in the callbacks and the decision in a pure function of the inputs: it is
  easier to test, to reason about and to reuse on the real robot.
- Saturate the outputs (`clamp` with `V_MAX`, `W_MAX`); the simulator clips anyway, but
  your own limits make the behaviour predictable.
- Always publish at a steady rate (the template's `rospy.Rate(20)` loop): the robot stops
  0.5 s after the last command.
- Expect noise: compare against thresholds with some margin, and filter when needed (see
  [Sensor noise model](noise-model.md)).
