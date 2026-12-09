import math

import pytest
from build123d import Align, Box, Cylinder, GeomType, Pos

from forge.models.window_controller.config import Config
from forge.models.window_controller.housing import build_housing
from forge.models.window_controller.panel import build_panel
from tests.models.window_controller.assembly import build


@pytest.mark.parametrize(
    "config",
    [
        Config(),
        Config(
            housing={"width": 120, "depth": 60, "angle": 30},
            panel={"thickness": 5, "shaft_height": 23},
            interfaces={
                "panel_fasteners": {"side_inset": 4, "top_inset": 12, "bottom_inset": 12, "clearance_diameter": 4}
            },
        ),
    ],
)
def test_flat_panel_dimensions_and_through_holes(config):
    panel = build_panel(config)
    bounds = panel.bounding_box()
    assert (bounds.min.X, bounds.min.Z, *bounds.max) == pytest.approx(
        (
            -config.panel_width / 2,
            0,
            config.panel_width / 2,
            config.panel_length,
            config.panel.thickness - 0.1 + config.panel.shelf_height,
        ),
        abs=1e-6,
    )
    assert -config.panel.thickness * math.tan(math.radians(config.housing.angle)) <= bounds.min.Y <= 1e-6
    assert panel.is_valid
    for x, y in config.panel_fastener_centers:
        assert [
            panel.is_inside((x, y, z)) for z in (0.1, config.panel.thickness / 2, config.panel.thickness - 0.1)
        ] == [False, False, False]
        assert panel.is_inside(
            (x + config.interfaces.panel_fasteners.clearance_diameter, y, config.panel.thickness / 2)
        )


@pytest.mark.parametrize(
    "config",
    [
        Config(),
        Config(
            housing={"angle": 30, "pad_width": 11},
            interfaces={"panel_fasteners": {"bottom_inset": 15}},
            exterior_radius=3,
            perfboard={"height": 25, "hole_spacing_z": 15, "floor_clearance": 5},
            openings={"button_y": 18, "button_z": 15, "button_outer_diameter": 12, "jack_y": 23},
        ),
    ],
)
def test_lower_panel_corners_meet_housing_without_underside_rounding(config):
    housing, panel, *_ = build(config)
    angle = math.radians(config.housing.angle)
    t = config.panel_length - 2
    points = []
    for side in (-1, 1):
        x = side * (config.panel_width / 2 - 3)
        for normal in (-0.15, 0.15):
            points.append(
                (
                    x,
                    t * math.cos(angle) + normal * math.sin(angle),
                    config.housing.height - t * math.sin(angle) + normal * math.cos(angle),
                )
            )
    assert [(housing.is_inside(point), panel.is_inside(point)) for point in points] == [
        (True, False),
        (False, True),
        (True, False),
        (False, True),
    ]


@pytest.mark.parametrize("radius", [1, 2])
def test_panel_exposed_side_edges_are_rounded_above_square_mating_face(radius):
    config = Config(exterior_radius=radius)
    panel = build_panel(config)
    x = config.panel_width / 2
    assert [
        panel.is_inside((x - inset, 10, height)) for inset, height in ((0.05, 0.05), (0.05, 2.95), (0.9, 2.95))
    ] == [True, False, True]


def test_panel_holes_must_fit_within_outline():
    with pytest.raises(ValueError):
        build_panel(Config(interfaces={"panel_fasteners": {"clearance_diameter": 11}}))


def test_built_panel_mates_with_pilots():
    config = Config(
        housing={"angle": 30},
        perfboard={"height": 25, "hole_spacing_z": 15, "floor_clearance": 5},
        openings={"button_y": 18, "button_z": 15, "button_outer_diameter": 12, "jack_y": 23},
    )
    housing, panel, *_ = build(config)
    angle = math.radians(config.housing.angle)
    for x, t in config.panel_fastener_centers:
        y, z = t * math.cos(angle), config.housing.height - t * math.sin(angle)
        assert not panel.is_inside((x, y + math.sin(angle), z + math.cos(angle)))
        assert not housing.is_inside((x, y - math.sin(angle), z - math.cos(angle)))
        x += 4
        assert panel.is_inside((x, y + math.sin(angle), z + math.cos(angle)))
    assert (housing & panel).volume == pytest.approx(0, abs=1e-7)


@pytest.mark.parametrize(
    "config",
    [
        Config(),
        Config(
            panel={
                "thickness": 5,
                "shelf_position": 50,
                "shelf_thickness": 8,
                "shelf_height": 50,
                "shaft_x": -15,
                "shaft_height": 24,
                "shaft_opening_diameter": 14,
                "shelf_screw_clearance_diameter": 4,
                "gusset_x_offset": -22,
                "gusset_width": 5,
                "gusset_length": 30,
                "gusset_height": 20,
            },
            interfaces={"panel_fasteners": {"bottom_inset": 12}},
        ),
    ],
)
def test_shelf_openings_and_joined_gusset(config):
    panel = build_panel(config)
    p = config.panel
    for x, z, diameter in [
        (p.shaft_x, p.shaft_height, p.shaft_opening_diameter),
        *((x, z, p.shelf_screw_clearance_diameter) for x, z in config.shelf_hole_centers),
    ]:
        assert [
            panel.is_inside((x, p.shelf_position + y, z))
            for y in (-p.shelf_thickness / 2 + 0.1, 0, p.shelf_thickness / 2 - 0.1)
        ] == [False, False, False]
        assert panel.is_inside((x + diameter / 2 + 0.3, p.shelf_position, z))
    x = p.shaft_x + p.gusset_x_offset + p.gusset_width / 2
    back = p.shelf_position - p.shelf_thickness / 2 + 0.1
    assert [
        panel.is_inside((x, back - p.gusset_length * fraction, p.thickness + p.gusset_height * height))
        for fraction, height in ((0.5, 0.2), (0.5, 0.8))
    ] == [True, False]
    assert panel.is_valid
    assert len(panel.solids()) == 1


@pytest.mark.parametrize(
    "panel",
    [
        {"shelf_position": 10},
        {"shelf_position": 100},
        {"gusset_x_offset": -100},
        {"shelf_thickness": 0.1},
        {"shelf_height": 0.1},
        {"thickness": 0.1},
    ],
)
def test_rejects_dimensions_without_supported_shelf_and_gusset(panel):
    with pytest.raises(ValueError):
        build_panel(Config(panel=panel))


def test_rejects_panel_fastener_that_intersects_side_roundover():
    config = Config(interfaces={"panel_fasteners": {"side_inset": 2, "bottom_inset": 15, "clearance_diameter": 3.4}})
    with pytest.raises(ValueError, match="side roundover"):
        build_panel(config)


@pytest.mark.parametrize("radius", [0.5, 2])
def test_shelf_top_end_edges_are_rounded(radius):
    config = Config(exterior_radius=radius)
    panel = build_panel(config)
    p = config.panel
    x = p.shelf_right_x
    top = p.thickness - 0.1 + p.shelf_height
    assert [
        panel.is_inside((x - dx, p.shelf_position, top - dz)) for dx, dz in ((0.05, 0.05), (0.8 * radius, 0.8 * radius))
    ] == [False, True]


@pytest.mark.parametrize(
    "config",
    [
        Config(panel={"shaft_height": 25.65, "shelf_motor_side_length": 43.75}),
        Config(panel={"shaft_height": 31.35, "shelf_motor_side_length": 24}),
    ],
)
def test_shelf_rejects_opening_intersecting_top_corner_roundover(config):
    with pytest.raises(ValueError, match="shelf openings.*roundover"):
        build_panel(config)


def test_shelf_screw_close_to_corner_roundover_remains_surrounded():
    c = Config(panel={"shaft_height": 24.15, "shelf_motor_side_length": 45})
    panel = build_panel(c)
    x, z = max(c.shelf_hole_centers)
    radius = c.panel.shelf_screw_clearance_diameter / 2
    assert [
        panel.is_inside(
            (x + (radius + delta) * math.cos(a), c.panel.shelf_position, z + (radius + delta) * math.sin(a))
        )
        for delta in (-0.02, 0.02)
        for a in (0, math.pi / 2, math.pi / 4)
    ] == [False] * 3 + [True] * 3


def test_panel_side_roundover_responds_to_configured_radius():
    x = Config().panel_width / 2 - 0.2
    assert [build_panel(Config(exterior_radius=r)).is_inside((x, 10, 2.8)) for r in (0.5, 2)] == [True, False]


@pytest.mark.parametrize("radius", [0.5, 2])
@pytest.mark.parametrize("housing", [{}, {"width": 120, "angle": 30}])
def test_housing_vertical_corners_round_with_radius(radius, housing):
    c = Config(
        exterior_radius=radius,
        housing=housing,
        perfboard={"height": 25, "hole_spacing_z": 15, "floor_clearance": 5},
        openings={"button_y": 18, "button_z": 15, "button_outer_diameter": 12, "jack_y": 23},
    )
    h = c.housing
    part = build_housing(c)
    assert [
        part.is_inside((side * (h.width / 2 - d), y, 8))
        for side in (-1, 1)
        for y in (0.05, h.depth - 0.05)
        for d in (0.05, radius)
    ] == [False, True] * 4


@pytest.mark.parametrize("panel_dimensions", [{}, {"thickness": 5, "gusset_width": 5, "shaft_height": 23}])
def test_gusset_exposed_sloping_edges_are_rounded(panel_dimensions):
    c = Config(panel=panel_dimensions, interfaces={"panel_fasteners": {"bottom_inset": 12}})
    p = c.panel
    panel = build_panel(c)
    x = p.shaft_x + p.gusset_x_offset
    back = p.shelf_position - p.shelf_thickness / 2 + 0.1
    y = back - p.gusset_length / 2
    z = p.thickness - 0.1 + (p.gusset_height + 0.1) / 2
    assert [panel.is_inside((x + dx, y, z - dz)) for dx, dz in ((0.05, 0.05), (1.5, 1.5))] == [False, True]


def test_gusset_is_rounded_when_width_equals_sloping_edge_length():
    c = Config(panel={"shaft_x": 0, "gusset_x_offset": -53, "gusset_width": math.hypot(25.1, 25.1)})
    p = c.panel
    panel = build_panel(c)
    x = p.shaft_x + p.gusset_x_offset
    back = p.shelf_position - p.shelf_thickness / 2 + 0.1
    y = back - p.gusset_length / 2
    z = p.thickness - 0.1 + (p.gusset_height + 0.1) / 2
    assert [
        panel.is_inside((edge + side * dx, y, z - dz))
        for edge, side in ((x, 1), (x + p.gusset_width, -1))
        for dx, dz in ((0.05, 0.05), (1.5, 1.5))
    ] == [False, True, False, True]
    assert panel.is_valid and len(panel.solids()) == 1


def test_corner_rounding_rejects_pilots_in_roundover():
    with pytest.raises(ValueError, match="corner roundover"):
        build_housing(Config(interfaces={"panel_fasteners": {"side_inset": 2, "top_inset": 9, "bottom_inset": 9}}))
    with pytest.raises(ValueError, match="pads"):
        build_housing(Config(housing={"pad_width": 7}))


@pytest.mark.parametrize("radius", [0.5, 2])
def test_gusset_panel_junction_is_rounded_without_entering_motor_envelope(radius):
    c = Config(exterior_radius=radius)
    p = c.panel
    panel = build_panel(c)
    x = p.shaft_x + p.gusset_x_offset + p.gusset_width
    back = p.shelf_position - p.shelf_thickness / 2
    assert panel.is_inside((x + radius * 0.1, back - 10, p.thickness + radius * 0.1))
    motor = Pos(p.shaft_x - 14.5, 0, p.shaft_height - 17) * Box(78, back, 32, align=(Align.MIN, Align.MIN, Align.MIN))
    assert (panel & motor).volume == pytest.approx(0, abs=1e-7)


def test_gusset_panel_junction_radius_fits_available_motor_clearance():
    c = Config(panel={"gusset_x_offset": -19})
    p = c.panel
    panel = build_panel(c)
    x = p.shaft_x + p.gusset_x_offset + p.gusset_width
    y = p.shelf_position - p.shelf_thickness / 2 - 10
    assert [panel.is_inside((x + d, y, p.thickness + d)) for d in (0.05, 0.45)] == [True, False]
    assert panel.is_valid and len(panel.solids()) == 1


def test_gusset_junction_rejects_missing_motor_clearance():
    with pytest.raises(ValueError, match="clearance from the motor"):
        build_panel(Config(panel={"gusset_x_offset": -18}))


@pytest.mark.parametrize("offset", [-21, -23])
def test_shelf_left_edge_aligns_with_gusset(offset):
    c = Config(panel={"gusset_x_offset": offset})
    p = c.panel
    panel = build_panel(c)
    left = p.shaft_x + offset
    assert [panel.is_inside((x, p.shelf_position, p.thickness + 10)) for x in (left - 0.2, left + 0.2)] == [
        False,
        True,
    ]
    assert panel.is_valid and len(panel.solids()) == 1


def test_shelf_rejects_bolt_opening_outside_shortened_left_edge():
    c = Config(motor={"bolt_pattern": {"x_offsets": [-22, 24]}})
    with pytest.raises(ValueError, match="shelf openings"):
        build_panel(c)


def test_shortened_shelf_left_top_end_is_rounded():
    c = Config()
    p = c.panel
    panel = build_panel(c)
    left = p.shaft_x + p.gusset_x_offset
    top = p.thickness - 0.1 + p.shelf_height
    assert [panel.is_inside((left + d, p.shelf_position, top - d)) for d in (0.05, 1.6)] == [False, True]


@pytest.mark.parametrize(
    "config", [Config(), Config(exterior_radius=1, panel={"shelf_position": 50, "shelf_thickness": 8})]
)
def test_shelf_panel_roomward_junction_has_concave_roundover(config):
    p = config.panel
    panel = build_panel(config)
    face = p.shelf_position + p.shelf_thickness / 2
    r = config.exterior_radius
    assert [panel.is_inside((0, face + y * r, p.thickness + z * r)) for y, z in ((0.1, 0.1), (0.9, 0.9))] == [
        True,
        False,
    ]
    assert panel.is_valid and len(panel.solids()) == 1


@pytest.mark.parametrize("radius", [0.5, 2])
def test_gusset_shelf_junction_has_concave_roundover_outside_motor(radius):
    c = Config(exterior_radius=radius)
    p = c.panel
    panel = build_panel(c)
    x = p.shaft_x + p.gusset_x_offset + p.gusset_width
    face = p.shelf_position - p.shelf_thickness / 2
    assert [panel.is_inside((x + radius * a, face - radius * b, 15)) for a, b in ((0.1, 0.1), (0.9, 0.9))] == [
        True,
        False,
    ]
    motor = Pos(p.shaft_x - 14.5, 0, p.shaft_height - 17) * Box(78, face, 32, align=(Align.MIN, Align.MIN, Align.MIN))
    assert (panel & motor).volume == pytest.approx(0, abs=1e-7)


def test_low_shelf_opening_remains_clear_through_roomward_blend():
    c = Config(panel={"shaft_height": 12.8}, motor={"envelope_below_shaft": 8})
    p = c.panel
    panel = build_panel(c)
    x, z = c.shelf_hole_centers[0]
    face = p.shelf_position + p.shelf_thickness / 2
    assert not panel.is_inside((x, face + 1.1, z - 1.2))


@pytest.mark.parametrize("length", [80, 70])
def test_shelf_width_uses_gusset_width_and_configured_motor_side_length(length):
    c = Config(panel={"shelf_motor_side_length": length})
    p = c.panel
    panel = build_panel(c)
    left = p.shaft_x + p.gusset_x_offset
    right = left + p.gusset_width + length
    assert [
        panel.is_inside((x, p.shelf_position, p.thickness + 10))
        for x in (left - 0.1, left + 0.1, right - 0.1, right + 0.1)
    ] == [False, True, True, False]
    assert panel.is_valid and len(panel.solids()) == 1


def test_default_shelf_height_is_35_mm():
    assert Config().panel.shelf_height == 35


@pytest.mark.parametrize("shaft_height, radius", [(21, 1), (22, 2)])
def test_shelf_panel_motor_side_blend_fits_vertical_motor_clearance(shaft_height, radius):
    c = Config(panel={"shaft_height": shaft_height, "shelf_height": 40})
    p = c.panel
    panel = build_panel(c)
    face = p.shelf_position - p.shelf_thickness / 2
    assert [panel.is_inside((0, face - radius * d, p.thickness + radius * d)) for d in (0.1, 0.9)] == [True, False]
    motor = Pos(p.shaft_x - 14.5, 0, p.shaft_height - 17) * Box(78, face, 32, align=(Align.MIN, Align.MIN, Align.MIN))
    assert (panel & motor).volume == pytest.approx(0, abs=1e-7)


def test_motor_side_blend_rejects_no_vertical_clearance():
    with pytest.raises(ValueError, match="motor-side shelf.*clearance"):
        build_panel(Config(panel={"shaft_height": 20}))


def test_default_shelf_ends_half_millimeter_before_assumed_motor_envelope():
    c = Config()
    motor_right = c.panel.shaft_x - c.motor.envelope_negative_x_from_shaft + c.motor.envelope_length
    assert motor_right - c.panel.shelf_right_x == pytest.approx(0.5)


def test_shelf_rejects_right_end_outside_panel():
    with pytest.raises(ValueError, match="Shelf and gusset must attach within the panel"):
        build_panel(Config(panel={"shelf_motor_side_length": 120}))


def test_shelf_rejects_right_end_crossing_motor_bolt_opening():
    with pytest.raises(ValueError, match="shelf openings"):
        build_panel(Config(panel={"shelf_motor_side_length": 40}))


def test_rejects_panel_fastener_path_obstructed_by_shelf_blend():
    c = Config(
        panel={"shelf_position": 52.71067811865476},
        interfaces={"panel_fasteners": {"side_inset": 35, "bottom_inset": 15}},
    )
    with pytest.raises(ValueError, match="Panel fastener.*obstructed"):
        build_panel(c)


def test_rejects_panel_fastener_path_obstructed_by_gusset():
    c = Config(interfaces={"panel_fasteners": {"side_inset": 25, "top_inset": 25, "bottom_inset": 25}})
    with pytest.raises(ValueError, match="Panel fastener.*obstructed"):
        build_panel(c)


def test_panel_fastener_paths_remain_clear_near_shelf():
    c = Config(panel={"shelf_position": 48.5}, interfaces={"panel_fasteners": {"side_inset": 35}})
    panel = build_panel(c)
    radius = c.interfaces.panel_fasteners.clearance_diameter / 2
    height = panel.bounding_box().max.Z
    assert [
        (panel & (Pos(x, y, 0) * Cylinder(radius, height, align=(Align.CENTER, Align.CENTER, Align.MIN)))).volume
        for x, y in c.panel_fastener_centers
    ] == pytest.approx([0, 0, 0, 0], abs=1e-7)
    assert panel.is_valid and len(panel.solids()) == 1


def test_rejects_partial_obstruction_at_edge_of_panel_fastener_path():
    c = Config(interfaces={"panel_fasteners": {"side_inset": 27.5, "top_inset": 25, "bottom_inset": 25}})
    with pytest.raises(ValueError, match="Panel fastener.*obstructed"):
        build_panel(c)


@pytest.mark.parametrize(
    "config, radius",
    [
        (Config(), 2),
        (Config(exterior_radius=0.5), 0.5),
        (Config(panel={"shelf_thickness": 3}), 1.5),
        (Config(exterior_radius=1, panel={"shelf_position": 50, "shelf_thickness": 8}), 1),
    ],
)
def test_both_shelf_top_edges_are_rounded(config, radius):
    p = config.panel
    panel = build_panel(config)
    top = p.thickness - 0.1 + p.shelf_height
    roomward = p.shelf_position + p.shelf_thickness / 2
    motorward = p.shelf_position - p.shelf_thickness / 2
    assert [panel.is_inside((10, roomward - d, top - d)) for d in (0.05, radius * 0.8)] == [False, True]
    assert [panel.is_inside((10, motorward + d, top - d)) for d in (0.05, radius * 0.8)] == [False, True]
    assert panel.is_valid and len(panel.solids()) == 1


def test_roomward_shelf_top_rounding_rejects_opening_too_close_to_top():
    with pytest.raises(ValueError, match="shelf openings.*roundover"):
        build_panel(Config(panel={"shaft_height": 25.65}))


@pytest.mark.parametrize("config", [Config(), Config(exterior_radius=0.5, panel={"shelf_thickness": 8})])
def test_shelf_right_vertical_edges_are_rounded(config):
    p = config.panel
    part = build_panel(config)
    r = min(config.exterior_radius, p.shelf_height / 3, p.shelf_thickness / 2)
    assert [
        part.is_inside((p.shelf_right_x - d, p.shelf_position + side * (p.shelf_thickness / 2 - d), 15))
        for side in (-1, 1)
        for d in (0.05, r * 0.8)
    ] == [False, True, False, True]


def test_shelf_rejects_opening_intersecting_right_vertical_roundover():
    with pytest.raises(ValueError, match="shelf openings.*roundover"):
        build_panel(Config(panel={"shelf_motor_side_length": 43}))


@pytest.mark.parametrize(
    "config",
    [
        Config(),
        Config(exterior_radius=0.5),
        Config(panel={"thickness": 5, "shaft_height": 23}, interfaces={"panel_fasteners": {"bottom_inset": 12}}),
        Config(exterior_radius=1, panel={"shelf_position": 50, "shelf_thickness": 8}),
    ],
)
def test_support_junctions_transition_around_ends_and_gusset_tip(config):
    p = config.panel
    panel = build_panel(config)
    gusset_right = p.shelf_left_x + p.gusset_width
    motor_face = p.shelf_position - p.shelf_thickness / 2
    room_face = p.shelf_position + p.shelf_thickness / 2
    r = min(
        config.exterior_radius,
        p.gusset_width / 3,
        p.gusset_height / 3,
        p.gusset_length / 3,
        p.shaft_height - config.motor.envelope_below_shaft - p.thickness,
        p.shaft_x - config.motor.envelope_negative_x_from_shaft - gusset_right,
    )
    assert [
        panel.is_inside(point)
        for point in (
            (p.shelf_left_x - 0.5 * r, room_face + 0.5 * r, p.thickness + 0.05 * r),
            (p.shelf_left_x - 1.5 * r, room_face + 0.5 * r, p.thickness + 0.05 * r),
            (p.shelf_right_x - 0.1 * r, room_face + 0.5 * r, p.thickness + 0.05 * r),
            (p.shelf_right_x - 0.1 * r, motor_face - 0.5 * r, p.thickness + 0.05 * r),
            (gusset_right + 0.1 * r, motor_face - 0.1 * r, p.thickness + p.gusset_height - 0.5 * r),
            *((gusset_right + d * r, motor_face - d * r, p.thickness + 10) for d in (0.1, 0.8)),
            *((gusset_right + d * r, motor_face - 10, p.thickness + d * r) for d in (0.1, 0.8)),
        )
    ] == [True, False, False, False, False, True, False, True, False]
    end_caps = [
        face
        for face in panel.faces()
        if face.geom_type == GeomType.PLANE
        and math.isclose(face.bounding_box().min.X, p.shelf_right_x, abs_tol=1e-6)
        and math.isclose(face.bounding_box().max.X, p.shelf_right_x, abs_tol=1e-6)
        and face.bounding_box().min.Z >= p.thickness - 1e-6
        and (face.bounding_box().min.Y >= room_face - 1e-6 or face.bounding_box().max.Y <= motor_face + 1e-6)
    ]
    assert end_caps == []
    gusset_caps = [
        face
        for face in panel.faces()
        if face.geom_type == GeomType.PLANE
        and face.bounding_box().min.X >= gusset_right - 1e-6
        and face.bounding_box().max.X > gusset_right + 0.01
        and face.bounding_box().max.Y <= motor_face + 1e-6
        and face.bounding_box().min.Z > p.thickness + p.gusset_height - 3 * r
    ]
    assert gusset_caps == []
    motor = Pos(
        p.shaft_x - config.motor.envelope_negative_x_from_shaft,
        0,
        p.shaft_height - config.motor.envelope_below_shaft,
    ) * Box(
        config.motor.envelope_length,
        motor_face,
        config.motor.envelope_height,
        align=(Align.MIN, Align.MIN, Align.MIN),
    )
    assert (panel & motor).volume == pytest.approx(0, abs=1e-7)
    assert panel.is_valid and len(panel.solids()) == 1


def test_support_blend_fits_near_sloped_panel_end():
    c = Config(
        panel={"shelf_position": 50, "shelf_thickness": 8},
        housing={"angle": 30},
        openings={"button_y": 18, "button_z": 13, "jack_y": 16, "jack_z": 10},
    )
    p = c.panel
    panel = build_panel(c)
    face = p.shelf_position + p.shelf_thickness / 2
    assert [panel.is_inside((0, face + d, p.thickness + d)) for d in (0.05, 0.4)] == [True, False]
    assert panel.is_valid and len(panel.solids()) == 1


@pytest.mark.parametrize(
    "angle, thickness, inset, valid",
    [
        (45, 5, 6, False),
        (45, 3, 5.4, False),
        (45, 3, 5.7, True),
        (45, 3, 6, True),
        (30, 3, 4.5, False),
        (30, 3, 4.8, True),
        (60, 3, 7.3, False),
        (60, 3, 7.6, True),
    ],
)
def test_lower_clearance_holes_remain_enclosed_by_rounded_front_edge(angle, thickness, inset, valid):
    config = Config(
        housing={"angle": angle},
        panel={"thickness": thickness, "shaft_height": 23},
        interfaces={"panel_fasteners": {"bottom_inset": inset}},
        perfboard={"height": 25, "hole_spacing_z": 15, "floor_clearance": 5},
        openings={"button_y": 18, "button_z": 15, "button_outer_diameter": 12, "jack_y": 23},
    )
    if not valid:
        with pytest.raises(ValueError, match="front edge"):
            build_panel(config)
        return
    panel = build_panel(config)
    radius = config.interfaces.panel_fasteners.clearance_diameter / 2
    for x, t in config.panel_fastener_centers[1::2]:
        assert [panel.is_inside((x, t + radius + 0.01, z)) for z in (0.01, thickness - 0.01)] == [True, True]
