import pytest
from build123d import Align, Cylinder, Plane, Pos, Rot, Sphere

from forge.boss import wall_connected_boss


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("angle", [30, 45])
def test_wall_connected_boss_has_straight_web_and_round_end(side, angle):
    cylinder = Pos(side * 5, 10, 20) * Rot(-angle, 0, 0) * Cylinder(2, 6, align=(Align.CENTER, Align.CENTER, Align.MAX))
    boss, web = wall_connected_boss(cylinder, Plane(origin=(side * 10, 0, 0), z_dir=(-side, 0, 0)))
    point = Pos(side * 5, 10, 20) * Rot(-angle, 0, 0)
    assert [
        boss.is_inside((point * Pos(side * x, y, -3)).position) for x, y in [(4, 1.9), (4, 2.1), (-1.9, 0), (-1.9, 1.9)]
    ] == [True, False, True, False]
    assert web.is_valid and boss.is_valid and len(boss.solids()) == 1


def test_wall_connected_boss_on_wall_needs_no_web():
    cylinder = Cylinder(2, 6)
    boss, web = wall_connected_boss(cylinder, Plane.YZ)
    assert (web, boss.volume, boss.is_valid) == (None, pytest.approx(cylinder.volume), True)


def test_wall_connected_boss_rejects_unsupported_geometry():
    with pytest.raises(ValueError, match="cylinder"):
        wall_connected_boss(Sphere(2), Plane.YZ)
    with pytest.raises(ValueError, match="vertical wall"):
        wall_connected_boss(Cylinder(2, 4), Plane.XY)
    with pytest.raises(ValueError, match="parallel"):
        wall_connected_boss(Rot(0, 90, 0) * Cylinder(2, 4), Plane.YZ)
