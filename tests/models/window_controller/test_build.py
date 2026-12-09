import math

import pytest
from pydantic import ValidationError

from forge.models.window_controller.config import Config
from forge.models.window_controller.housing import build_housing
from tests.models.window_controller.assembly import build


def test_default_body_bounds_and_material():
    shape = build_housing(Config())
    bounds = shape.bounding_box()
    height = 15 + 50 * math.tan(math.radians(45))
    assert (*bounds.min, bounds.max.X, bounds.max.Y) == pytest.approx((-68, 0, 0, 68, 76), abs=1e-6)
    assert height - Config().upper_profile_radius < bounds.max.Z <= height
    assert shape.is_valid
    assert [
        shape.is_inside(point)
        for point in [
            (0, 25, 1),
            (0, 1, 10),
            (0, 49, 10),
            (66, 25, 10),
            (0, 25, 5),
            (0, 25, height),
            (0, -1, 1),
        ]
    ] == [True, True, True, True, False, False, False]


def test_dimensions_and_independent_thicknesses_are_configurable():
    config = Config(
        housing=dict(width=100, depth=40, short_height=20, angle=30, end_wall=4, side_rail=8, floor=5),
        perfboard={"width": 70, "height": 25, "hole_spacing_x": 60, "hole_spacing_z": 15, "floor_clearance": 5},
        interfaces={"panel_fasteners": {"side_inset": 4, "bottom_inset": 15}},
        openings={
            "notch_t": 23,
            "notch_length": 4,
            "button_y": 13,
            "button_z": 16,
            "button_diameter": 6,
            "button_outer_diameter": 8,
            "jack_y": 17,
            "jack_z": 12,
            "jack_diameter": 6,
            "jack_outer_diameter": 8,
        },
    )
    shape = build_housing(config)
    bounds = shape.bounding_box()
    assert (*bounds.min, *bounds.max) == pytest.approx(
        (-50, 0, 0, 50, 66, 20 + 40 * math.tan(math.radians(30))), abs=1e-6
    )
    assert [
        shape.is_inside(point)
        for point in [
            (0, 20, 4),
            (0, 3, 8),
            (0, 37, 8),
            (45, 20, 8),
            (0, 20, 6),
            (41, 20, 8),
            (0, 5, 8),
        ]
    ] == [True, True, True, True, False, False, False]


@pytest.mark.parametrize(
    "values",
    [
        {"width": 0},
        {"depth": -1},
        {"short_height": 0},
        {"angle": 0},
        {"angle": 90},
        {"end_wall": 0},
        {"side_rail": 0},
        {"floor": 0},
        {"width": 18},
        {"depth": 6},
        {"short_height": 3},
    ],
)
def test_rejects_dimensions_without_a_hollow_body(values):
    with pytest.raises(ValidationError):
        Config(housing=values)


@pytest.mark.parametrize(
    "config",
    [
        Config(),
        Config(
            housing={
                "width": 120,
                "depth": 60,
                "angle": 30,
                "end_wall": 5,
                "extension_width": 8,
                "extension_length": 20,
                "extension_height": 5,
            },
            perfboard={"width": 70, "height": 25, "hole_spacing_x": 60, "hole_spacing_z": 15, "floor_clearance": 5},
            openings={"button_y": 18, "button_z": 15, "button_outer_diameter": 12, "jack_y": 23},
            interfaces={
                "panel_fasteners": {"side_inset": 4, "top_inset": 12, "bottom_inset": 12, "pilot_depth": 5},
                "restraint": {"attachment_height": 10},
            },
        ),
    ],
)
def test_housing_interfaces_and_ears(config):
    shape = build_housing(config)
    h = config.housing
    a = math.radians(h.angle)
    for x, t in config.panel_fastener_centers:
        y, z = t * math.cos(a), h.height - t * math.sin(a)
        assert [
            shape.is_inside((x, y - d * math.sin(a), z - d * math.cos(a)))
            for d in (
                1,
                config.interfaces.panel_fasteners.pilot_depth - 0.1,
                config.interfaces.panel_fasteners.pilot_depth + 0.2,
            )
        ] == [False, False, True]
    for x, z in config.restraint_attachment_centers:
        assert [shape.is_inside((x, y, z)) for y in (0.2, 7.9, 8.1)] == [False, False, True]
        assert shape.is_inside((x + config.interfaces.restraint.attachment_diameter, h.end_wall / 2, z))
    for x in (-h.width / 2 + h.extension_width / 2, h.width / 2 - h.extension_width / 2):
        assert shape.is_inside((x, h.depth + h.extension_length / 2, h.extension_height / 2))
    assert not shape.is_inside((0, h.depth + h.extension_length / 2, h.extension_height / 2))
    assert shape.is_valid


@pytest.mark.parametrize(
    "interfaces",
    [
        {"panel_fasteners": {"side_inset": 20}},
        {"panel_fasteners": {"top_inset": 40, "bottom_inset": 40}},
        {"panel_fasteners": {"top_inset": 35, "bottom_inset": 35}},
        {"panel_fasteners": {"pilot_depth": 100}},
        {"restraint": {"attachment_pilot_depth": 50}},
        {"restraint": {"attachment_height": 1}},
    ],
)
def test_rejects_housing_holes_that_cannot_be_supported(interfaces):
    with pytest.raises(ValueError):
        build_housing(Config(interfaces=interfaces))


def test_unbuilt_parts_do_not_prevent_housing_build():
    shape = build_housing(Config(panel={"shelf_position": 200}, coupling={"diameter": 9}))
    assert shape.is_valid


@pytest.mark.parametrize("housing", [{"extension_width": 68}, {"extension_height": 16}])
def test_rejects_ears_that_overlap_or_exceed_slope(housing):
    with pytest.raises(ValueError):
        build_housing(Config(housing=housing))


def test_accepts_pilots_with_minimum_pad_margin():
    shape = build_housing(Config(interfaces={"panel_fasteners": {"side_inset": 2.25, "bottom_inset": 15}}))
    assert shape.is_valid


@pytest.mark.parametrize(
    "config",
    [
        Config(),
        Config(
            housing={"angle": 30, "extension_width": 8, "extension_length": 20, "extension_height": 5},
            perfboard={"height": 25, "hole_spacing_z": 15, "floor_clearance": 5},
            openings={"button_y": 18, "button_z": 15, "button_outer_diameter": 12, "jack_y": 23},
        ),
    ],
)
def test_ear_roots_fill_front_corners_below_ear_but_remain_rounded_above(config):
    h = config.housing
    housing, panel, *_ = build(config)
    points = [
        (sign * (h.width / 2 - 0.1), h.depth + dy, z)
        for sign in (-1, 1)
        for z in (h.extension_height / 2, h.extension_height + config.exterior_radius + 0.5)
        for dy in (-0.1, 0.1)
    ]
    assert [housing.is_inside(point) for point in points] == [True, True, False, False] * 2
    assert housing.is_valid and len(housing.solids()) == 1
    assert (housing & panel).volume == pytest.approx(0, abs=1e-7)


@pytest.mark.parametrize("width", [4, 10, 16])
def test_ear_roots_have_concave_top_fillet_without_losing_contact_surface(width):
    config = Config(housing={"extension_width": width})
    h = config.housing
    part = build_housing(config)
    assert [
        part.is_inside((sign * (h.width / 2 - width / 2), h.depth + dy, h.extension_height + dz))
        for sign in (-1, 1)
        for dy, dz in ((0.1, 0.1), (1.8, 1.8), (3, -0.1))
    ] == [True, False, True] * 2
    assert part.is_valid and len(part.solids()) == 1


def test_ear_fillet_wraps_rounded_outer_corners_without_square_caps():
    config = Config()
    h = config.housing
    part = build_housing(config)
    assert [
        part.is_inside((sign * (h.width / 2 - dx), h.depth + dy, h.extension_height + 0.2))
        for sign in (-1, 1)
        for dx, dy in ((0.05, -1.5), (0.05, -1), (0.05, 0.2), (0.5, 0.2), (1, 0.2), (2.5, 0.2))
    ] == [True, True, False, False, False, True] * 2


def test_rejects_ear_at_short_wall_height_without_room_for_fillet():
    with pytest.raises(ValueError, match="ear.*fillet"):
        build_housing(Config(housing={"extension_height": 15}))


def test_build_composes_housing_and_mated_panel():
    config = Config(housing={"extension_length": 20})
    housing, panel, *_ = build(config)
    reference = build_housing(config)
    assert (housing - reference).volume == pytest.approx(0, abs=1e-7)
    assert (reference - housing).volume == pytest.approx(0, abs=1e-7)
    angle = math.radians(config.housing.angle)
    for x, t in config.panel_fastener_centers:
        y, z = t * math.cos(angle), config.housing.height - t * math.sin(angle)
        assert not panel.is_inside((x, y + math.sin(angle), z + math.cos(angle)))
        assert panel.is_inside((x + 4, y + math.sin(angle), z + math.cos(angle)))
    assert (housing & panel).volume == pytest.approx(0, abs=1e-7)
