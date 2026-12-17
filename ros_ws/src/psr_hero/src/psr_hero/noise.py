"""Sensor noise model of the ROS bridge (pure Python, no ROS dependency).

Every noisy quantity (one axis of one robot's odometry, one lidar beam, ...) has
its own channel. A channel draws zero-mean Gaussian errors whose standard
deviation is not constant: it drifts slowly between a minimum and a maximum
(a mean-reverting random walk with time scale TAU), and every error is clipped
to a largest absolute value. The bridge publishes the current variance of each
odometry channel in the message covariance, so a filter can use it.
"""
import math
import random

# (minimum sigma, maximum sigma, largest error) of each kind of quantity
NOISE = {
    "xy": (0.01, 0.05, 0.15),  # m, odometry position (per axis)
    "yaw": (math.radians(1.0), math.radians(5.0), math.radians(15.0)),  # rad, odometry heading
    "v": (0.005, 0.02, 0.06),  # m/s, odometry forward speed
    "w": (0.02, 0.10, 0.30),  # rad/s, odometry turn rate
    "laser": (0.002, 0.008, 0.024),  # m, each lidar beam that hits something
    "ball": (0.005, 0.02, 0.06),  # m, ball and flag positions (per axis)
    "ball_v": (0.005, 0.02, 0.06),  # m/s, ball velocity (per axis)
}


class VaryingNoise:
    """Gaussian noise whose standard deviation drifts between lo and hi (mean-reverting walk)."""

    TAU = 5.0  # s, time scale of the changes in the standard deviation

    def __init__(self, rng, lo, hi, clip):
        self.rng, self.lo, self.hi, self.clip = rng, lo, hi, clip
        self.s = rng.random()  # position of the current sigma between lo (0) and hi (1)
        self.t = None

    def sigma(self, t):
        """Standard deviation at time t (s); t must not go backwards."""
        if self.t is not None:
            dt = min(max(t - self.t, 0.0), 1.0)
            self.s += -(self.s - 0.5) * dt / self.TAU + 0.5 * math.sqrt(dt / self.TAU) * self.rng.gauss(0.0, 1.0)
            self.s = min(max(self.s, 0.0), 1.0)
        self.t = t
        return self.lo + (self.hi - self.lo) * self.s

    def sample(self, t):
        """(error, sigma) at time t; the error is clipped to [-clip, clip]."""
        sigma = self.sigma(t)
        return min(max(self.rng.gauss(0.0, sigma), -self.clip), self.clip), sigma


class SensorNoise:
    """All noise channels of the bridge. Disabled, it returns (0, 0) for everything."""

    def __init__(self, enabled, seed=None):
        self.enabled = enabled
        self.rng = random.Random(seed)
        self.gens = {}

    def __call__(self, key, kind, t):
        """(error, sigma) for one quantity; `key` identifies the channel, `kind` a NOISE entry."""
        if not self.enabled:
            return 0.0, 0.0
        g = self.gens.get(key)
        if g is None:
            g = self.gens[key] = VaryingNoise(self.rng, *NOISE[kind])
        return g.sample(t)


def noisy_range(d, error, range_min, range_max):
    """Lidar reading with noise: a beam that hits nothing keeps reporting range_max."""
    if d >= range_max - 1e-6:
        return d
    return min(max(d + error, range_min), range_max)
