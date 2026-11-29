import math

import pytest
from build123d import Align, Box, Cylinder, Plane, Pos, Rot, Sphere

from forge.support import wall_support


def test_cylinder_support_follows_curved_underside_to_rear_wall():
    boss = Pos(0, 3, 12) * Rot(-90, 0, 0) * Cylinder(2, 5, align=(Align.CENTER, Align.CENTER, Align.MIN))
    support = wall_support(boss, Plane(origin=(0, 3, 0), z_dir=(0, 1, 0)), 45)
    assert [support.is_inside(point) for point in [(0, 5, 7.5), (1.9, 5, 7.5), (0, 5, 6.9)]] == [
        True,
        False,
        False,
    ]
    assert support.bounding_box().min.Y == pytest.approx(3)
    assert support.is_valid and len(support.solids()) == 1


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("angle", [30, 45, 60])
def test_tilted_box_support_reaches_either_side_wall(side, angle):
    pad = Pos(side * 7, 10, 20) * Rot(-30, 0, 0) * Box(6, 4, 5)
    support = wall_support(pad, Plane(origin=(side * 10, 0, 0), z_dir=(-side, 0, 0)), angle)
    bounds = support.bounding_box()
    assert (bounds.max.X if side == 1 else bounds.min.X) == pytest.approx(side * 10)
    assert support.is_valid and len(support.solids()) == 1


@pytest.mark.parametrize("side", [-1, 1])
def test_cylinder_support_reaches_opposite_side_walls(side):
    boss = Pos(side * 5, 0, 12) * Rot(0, side * 90, 0) * Cylinder(2, 5, align=(Align.CENTER, Align.CENTER, Align.MIN))
    support = wall_support(boss, Plane(origin=(side * 5, 0, 0), z_dir=(side, 0, 0)))
    bounds = support.bounding_box()
    assert (bounds.min.X if side == 1 else bounds.max.X) == pytest.approx(side * 5)
    assert support.is_inside((side * 7, 0, 8))
    assert not support.is_inside((side * 7, 1.9, 8))
    assert support.is_valid and len(support.solids()) == 1


@pytest.mark.parametrize("angle", [30, 45, 60])
def test_slope_is_measured_from_horizontal(angle):
    boss = Pos(0, 3, 20) * Rot(-90, 0, 0) * Cylinder(2, 5, align=(Align.CENTER, Align.CENTER, Align.MIN))
    support = wall_support(boss, Plane(origin=(0, 3, 0), z_dir=(0, 1, 0)), angle)
    boundary = 20 - 2 - 3 * math.tan(math.radians(angle))
    assert [support.is_inside((0, 5, boundary + offset)) for offset in (-0.1, 0.1)] == [False, True]


def test_supports_cylinder_against_diagonal_vertical_wall():
    boss = (
        Rot(0, 0, 45) * Pos(0, 3, 12) * Rot(-90, 0, 0) * Cylinder(2, 5, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    wall = Plane(origin=(-3 / 2**0.5, 3 / 2**0.5, 0), z_dir=(-1, 1, 0))
    support = wall_support(boss, wall)
    point = (Rot(0, 0, 45) * Pos(0, 5, 8)).position
    assert support.is_inside(point)
    assert min((vertex.center() - wall.origin).dot(wall.z_dir) for vertex in support.vertices()) == pytest.approx(
        0, abs=1e-7
    )
    assert support.is_valid and len(support.solids()) == 1


def test_rejects_nonvertical_wall_and_vertical_cylinder():
    boss = Cylinder(2, 5)
    with pytest.raises(ValueError, match="vertical wall"):
        wall_support(boss, Plane.XY)
    with pytest.raises(ValueError, match="nonvertical cylinder"):
        wall_support(boss, Plane.XZ)


@pytest.mark.parametrize("angle", [0, 90, -1, 91])
def test_support_rejects_angles_outside_open_interval(angle):
    with pytest.raises(ValueError, match="angle"):
        wall_support(Pos(3, 0, 0) * Box(2, 2, 2), Plane.YZ, angle)


def test_support_rejects_feature_entirely_outside_wall():
    with pytest.raises(ValueError, match="interior"):
        wall_support(Pos(-2, 0, 0) * Box(2, 2, 2), Plane.YZ)


def test_rejects_unsupported_feature_shape():
    with pytest.raises(ValueError, match="shape"):
        wall_support(Sphere(2), Plane.XZ, 45)
