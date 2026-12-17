import math

import numpy as np
import pytest

from psr_sim.geometry import (
    BEAM_ANGLES,
    N_BEAMS,
    RANGE_MAX,
    RANGE_MIN,
    box_segments,
    cast_beams,
    wrap_angle,
)

NO_CIRCLES = np.zeros((0, 3))
NO_SEGMENTS = np.zeros((0, 4))


def test_beam_layout():
    assert N_BEAMS == 8
    assert BEAM_ANGLES[0] == pytest.approx(-math.pi)
    assert BEAM_ANGLES[4] == pytest.approx(0.0)  # beam 4 looks forward
    assert BEAM_ANGLES[6] == pytest.approx(math.pi / 2)  # beam 6 looks left


def test_nothing_in_range_reports_range_max():
    r = cast_beams(np.zeros(2), 0.0, NO_CIRCLES, NO_SEGMENTS)
    assert np.all(r == RANGE_MAX)


def test_wall_in_front():
    wall = np.array([[0.3, -1.0, 0.3, 1.0]])
    r = cast_beams(np.zeros(2), 0.0, NO_CIRCLES, wall)
    assert r[4] == pytest.approx(0.3)
    assert r[3] == pytest.approx(0.3 * math.sqrt(2))  # 45 degrees to the right
    assert r[0] == RANGE_MAX  # behind


def test_heading_rotates_the_beams():
    wall = np.array([[0.3, -1.0, 0.3, 1.0]])
    r = cast_beams(np.zeros(2), math.pi / 2, NO_CIRCLES, wall)  # facing +y: the wall is on the right
    assert r[2] == pytest.approx(0.3)
    assert r[4] == RANGE_MAX


def test_circle_hit_and_minimum_range():
    circle = np.array([[0.2, 0.0, 0.05]])
    r = cast_beams(np.zeros(2), 0.0, circle, NO_SEGMENTS)
    assert r[4] == pytest.approx(0.15)
    touching = cast_beams(np.zeros(2), 0.0, np.array([[0.01, 0.0, 0.05]]), NO_SEGMENTS)
    assert touching.min() >= RANGE_MIN


def test_box_segments_close_the_box():
    segs = box_segments(0.0, 0.0, 2.0, 1.0)
    assert len(segs) == 4
    for (_, _, x1, y1), (x0, y0, _, _) in zip(segs, segs[1:] + segs[:1]):
        assert (x1, y1) == pytest.approx((x0, y0))


@pytest.mark.parametrize("a", [-10.0, -math.pi, 0.0, 3.0, math.pi, 7.5])
def test_wrap_angle(a):
    w = wrap_angle(a)
    assert -math.pi <= w < math.pi
    assert math.sin(w) == pytest.approx(math.sin(a))
    assert math.cos(w) == pytest.approx(math.cos(a))
