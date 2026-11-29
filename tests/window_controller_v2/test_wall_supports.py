import math

import pytest

from forge.models.window_controller.config import Config
from forge.models.window_controller.housing import build_housing


def test_panel_boss_supports_reach_both_side_walls():
    config = Config()
    shape = build_housing(config)
    h, f = config.housing, config.interfaces.panel_fasteners
    angle = math.radians(h.angle)
    for x, t in config.panel_fastener_centers:
        side = math.copysign(1, x)
        y = t * math.cos(angle) - (f.pilot_depth + h.pad_margin) * math.sin(angle)
        z = h.height - t * math.sin(angle) - (f.pilot_depth + h.pad_margin) * math.cos(angle) - 0.5
        assert [shape.is_inside((side * distance, y, z)) for distance in (58.9, 59.1, 64.9, 65.1)] == [
            False,
            True,
            True,
            True,
        ]
    assert shape.is_valid and len(shape.solids()) == 1


@pytest.mark.parametrize("side_rail", [9, 10])
def test_pads_inside_side_walls_need_no_support_and_keep_blind_pilots(side_rail):
    config = Config(housing={"side_rail": side_rail})
    shape = build_housing(config)
    h, f = config.housing, config.interfaces.panel_fasteners
    angle = math.radians(h.angle)
    for x, t in config.panel_fastener_centers:
        y, z = t * math.cos(angle), h.height - t * math.sin(angle)
        assert [
            shape.is_inside((x, y - depth * math.sin(angle), z - depth * math.cos(angle)))
            for depth in (1, f.pilot_depth - 0.1, f.pilot_depth + 0.2)
        ] == [False, False, True]
    assert shape.is_inside((-39.5, 5, 11.75 - 4))
    assert shape.is_valid and len(shape.solids()) == 1


def test_configured_support_angle_changes_standoff_projection():
    shapes = [build_housing(Config(housing={"support_angle": angle})) for angle in (30, 45)]
    assert [shape.is_inside((-39.5, 5, 11.75 - 4.5)) for shape in shapes] == [False, True]


@pytest.mark.parametrize(
    "values, message",
    [
        (
            {
                "housing": {"support_angle": 60},
                "openings": {"notch_t": 30, "jack_y": 16, "jack_z": 22, "button_y": 18, "button_z": 13},
            },
            "floor",
        ),
        ({"housing": {"side_rail": 9, "support_angle": 60}}, "floor"),
        (
            {"openings": {"jack_y": 31, "jack_z": 13}, "interfaces": {"panel_fasteners": {"bottom_inset": 15}}},
            "openings",
        ),
        (
            {
                "housing": {"width": 150, "angle": 30, "side_rail": 4},
                "perfboard": {"width": 90, "height": 25, "hole_spacing_x": 70, "hole_spacing_z": 15},
                "openings": {"jack_y": 12, "jack_z": 21, "button_y": 18, "button_z": 13},
            },
            "openings",
        ),
    ],
)
def test_rejects_supports_that_hit_floor_or_hardware(values, message):
    with pytest.raises(ValueError, match=message):
        build_housing(Config(**values))


@pytest.mark.parametrize(
    "openings",
    [
        {"jack_y": 12, "jack_z": 21, "button_y": 18, "button_z": 13},
        {"jack_y": 16, "jack_z": 10, "button_y": 18, "button_z": 17},
    ],
)
def test_rejects_thirty_degree_panel_support_colliding_with_button_or_jack(openings):
    config = Config(
        housing={"angle": 30},
        perfboard={"height": 25, "hole_spacing_z": 15, "floor_clearance": 5},
        openings=openings,
    )
    with pytest.raises(ValueError, match="hardware openings"):
        build_housing(config)


@pytest.mark.parametrize("angle", [0, 90, float("nan")])
def test_rejects_invalid_support_angles(angle):
    with pytest.raises(ValueError):
        Config(housing={"support_angle": angle})
