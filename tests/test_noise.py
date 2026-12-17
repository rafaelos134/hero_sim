import math
import statistics

import pytest

from psr_hero.noise import NOISE, SensorNoise, VaryingNoise, noisy_range


def test_disabled_noise_is_exact():
    nz = SensorNoise(False, seed=1)
    assert nz(("x", 0), "xy", 0.0) == (0.0, 0.0)


def test_same_seed_same_errors():
    a, b = SensorNoise(True, seed=7), SensorNoise(True, seed=7)
    for k in range(50):
        t = 0.04 * k
        assert a(("x", 0), "xy", t) == b(("x", 0), "xy", t)


@pytest.mark.parametrize("kind", sorted(NOISE))
def test_sigma_stays_in_range_and_errors_are_clipped(kind):
    lo, hi, clip = NOISE[kind]
    nz = SensorNoise(True, seed=3)
    for k in range(5000):
        e, s = nz(kind, kind, 0.04 * k)
        assert lo - 1e-12 <= s <= hi + 1e-12
        assert abs(e) <= clip + 1e-12


def test_zero_mean_and_drifting_sigma():
    import random

    g = VaryingNoise(random.Random(5), 0.01, 0.05, 1.0)
    samples, sigmas = [], []
    for k in range(20000):
        e, s = g.sample(0.04 * k)
        samples.append(e)
        sigmas.append(s)
    assert abs(statistics.mean(samples)) < 0.002
    assert max(sigmas) - min(sigmas) > 0.01  # sigma is not constant
    assert 0.02 < statistics.pstdev(samples) < 0.04


def test_channels_are_independent():
    nz = SensorNoise(True, seed=11)
    xs = [nz(("x", 0), "xy", 0.04 * k)[0] for k in range(200)]
    ys = [nz(("x", 1), "xy", 0.04 * k)[0] for k in range(200)]
    assert xs != ys


def test_noisy_range():
    assert noisy_range(0.5, 0.01, 0.037, 0.5) == 0.5  # a free beam stays at range_max
    assert noisy_range(0.2, 0.01, 0.037, 0.5) == pytest.approx(0.21)
    assert noisy_range(0.04, -0.02, 0.037, 0.5) == 0.037
    assert noisy_range(0.495, 0.02, 0.037, 0.5) == 0.5


def test_yaw_noise_is_in_radians():
    lo, hi, clip = NOISE["yaw"]
    assert hi == pytest.approx(math.radians(5.0))
