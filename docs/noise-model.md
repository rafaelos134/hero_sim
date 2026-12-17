# Sensor noise model

The simulator computes exact poses and ranges. The ROS bridge adds noise before
publishing, so controllers face the same problems as on the real robot: odometry that
jumps by a few centimetres, a lidar that never returns the same value twice, and a
noise level that is not constant. The model lives in
`ros_ws/src/psr_hero/src/psr_hero/noise.py` (plain Python, unit-tested without ROS).

## Channels

Every noisy scalar is a **channel** with its own generator: the x of `hero_0`'s
odometry, beam 3 of `hero_2`'s lidar, the y of the ball, and so on. Channels are
independent of each other.

| Kind | Quantity | σ<sub>min</sub> | σ<sub>max</sub> | Clip |
|---|---|---|---|---|
| `xy` | position in `/hero_N/odom` (x and y, separately) | 1 cm | 5 cm | 15 cm |
| `yaw` | heading in `/hero_N/odom` | 1° | 5° | 15° |
| `v` | forward speed in `/hero_N/odom` | 0.5 cm/s | 2 cm/s | 6 cm/s |
| `w` | turn rate in `/hero_N/odom` | 0.02 rad/s | 0.1 rad/s | 0.3 rad/s |
| `laser` | each beam of `/hero_N/laser` that hits something | 2 mm | 8 mm | 2.4 cm |
| `ball` | `/ball/odom` position, `/flag/blue` and `/flag/red` (per axis) | 0.5 cm | 2 cm | 6 cm |
| `ball_v` | `/ball/odom` velocity (per axis) | 0.5 cm/s | 2 cm/s | 6 cm/s |

## A standard deviation that drifts

Each channel keeps a state \(s \in [0, 1]\) that places its current standard deviation
between the two limits,

\[
\sigma(t) = \sigma_{\min} + (\sigma_{\max} - \sigma_{\min})\, s(t),
\]

and \(s\) follows a mean-reverting random walk (a discretised Ornstein–Uhlenbeck
process) with time scale \(\tau = 5\) s, clipped to \([0, 1]\):

\[
s_{k+1} = s_k - \frac{s_k - 0.5}{\tau}\,\Delta t + 0.5 \sqrt{\frac{\Delta t}{\tau}}\;\xi_k,
\qquad \xi_k \sim \mathcal{N}(0, 1).
\]

The published value is the true value plus an error

\[
e_k \sim \mathcal{N}\!\left(0, \sigma(t_k)^2\right), \qquad e_k \leftarrow \min(\max(e_k, -c), c),
\]

where \(c\) is the clip of the channel. Errors are independent from one sample to the
next (white noise); only their spread changes slowly. A filter therefore helps, and the
right amount of filtering changes over time.

## Lidar

A beam that hits something reports \(\min(\max(d + e, r_{\min}), r_{\max})\). A beam that
hits nothing keeps reporting exactly \(r_{\max} = 0.5\) m, so "nothing in range" remains
easy to test with `r >= 0.5`.

## Covariance in the messages

Each `Odometry` carries the variances that generated its errors:

| Message | Index | Variance of |
|---|---|---|
| `pose.covariance` | 0, 7, 35 | x, y, yaw |
| `twist.covariance` | 0, 7, 35 | forward speed (ball: vx), ball vy, turn rate |

```python
sx2 = msg.pose.covariance[0]        # current variance of x (m^2)
syaw2 = msg.pose.covariance[35]     # current variance of yaw (rad^2)
```

This is what a Kalman filter needs for its measurement noise, and a simple way to
weight a moving average.

## Turning it off

```bash
PSR_NOISE=0 ./run.sh up goto        # exact values (full Docker setup)
PSR_NOISE=0 ./run.sh run goto       # student kit
rosrun psr_hero hero_bridge.py _noise:=0 _noise_seed:=42
```

`~noise_seed` makes the errors repeatable, which helps when comparing two versions of a
controller on the same noise.

## Things to try

- Plot `/hero_0/odom/pose/pose/position/x` with `rqt_plot` while the robot stands still.
- Compare a raw go-to-goal controller with one that averages the last few poses.
- Estimate the noise level online from the spread of the last samples and compare it
  with `pose.covariance[0]`.
