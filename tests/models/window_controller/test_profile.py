import math

import pytest

from forge.models.window_controller.config import Config
from forge.models.window_controller.housing import build_housing
from tests.models.window_controller.assembly import build


def test_rejects_upper_roundover_that_opens_thin_rear_wall():
    with pytest.raises(ValueError, match="rear wall"):
        build_housing(Config(housing={"end_wall": 0.1}, upper_profile_radius=3))


def test_rear_wall_accepts_thickness_just_beyond_roundover_intersection():
    radius = 3
    angle = math.radians(45)
    offset = 3 / math.cos(angle)
    d = radius * math.tan((math.pi / 2 + angle) / 2) - offset
    b = radius + d * math.tan(angle)
    intersection = (b - math.sqrt(b * b - d * d / math.cos(angle) ** 2)) * math.cos(angle) ** 2
    with pytest.raises(ValueError, match="rear wall"):
        build_housing(Config(housing={"end_wall": intersection - 0.001}, upper_profile_radius=radius))
    config = Config(housing={"end_wall": intersection + 0.001}, upper_profile_radius=radius)
    housing, panel, *_ = build(config)
    y = config.housing.end_wall - 0.0001
    seam = config.housing.height - y * math.tan(angle)
    assert housing.is_inside((0, y, seam - 0.0001))
    assert panel.is_inside((0, y, seam + 0.0001))


@pytest.mark.parametrize("angle", [30, 45])
@pytest.mark.parametrize("radius", [1, 2, 3])
def test_assembled_profile_is_closed_and_flush_at_both_ends(angle, radius):
    config = Config(
        housing={"angle": angle},
        upper_profile_radius=radius,
        perfboard={"height": 25, "hole_spacing_z": 15, "floor_clearance": 5} if angle == 30 else {},
        openings={"button_y": 18, "button_z": 15, "button_outer_diameter": 12, "jack_y": 23} if angle == 30 else {},
    )
    housing, panel, *_ = build(config)
    h = config.housing
    a = math.radians(angle)
    top = h.height + config.panel.thickness / math.cos(a)
    center_z = top - radius * math.tan((math.pi / 2 + a) / 2)

    for theta in (math.pi - 0.05, math.pi - 0.15, math.pi - 0.3):
        for delta, expected in ((-0.03, True), (0.03, False)):
            point = (0, radius + (radius + delta) * math.cos(theta), center_z + (radius + delta) * math.sin(theta))
            assert (housing.is_inside(point) or panel.is_inside(point)) is expected

    # Probe across the rear wall, including immediately above and below the seam.
    for y in (h.end_wall / 2, h.end_wall - 0.1):
        seam = h.height - y * math.tan(a)
        for dz in (-0.1, 0.1):
            point = (0, y, seam + dz)
            assert housing.is_inside(point) or panel.is_inside(point)
    assert panel.is_inside((0, h.depth - 0.1, h.short_height + 0.1))
    assert not panel.is_inside((0, h.depth + 0.1, h.short_height + 0.1))
    assert (housing & panel).volume == pytest.approx(0, abs=1e-7)
    assert housing.is_valid and panel.is_valid
    for x, t in config.panel_fastener_centers:
        y, z = t * math.cos(a), h.height - t * math.sin(a)
        assert not panel.is_inside((x, y + math.sin(a), z + math.cos(a)))
        assert not housing.is_inside((x, y - math.sin(a), z - math.cos(a)))
        assert panel.is_inside((x + 4, y + math.sin(a), z + math.cos(a)))
