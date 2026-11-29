import math

import pytest
from build123d import Align, Box, Pos, Rot

from forge.models.window_controller.bracket import build_bracket, build_bracket_assembly
from forge.models.window_controller.build import PART_NAMES, build
from forge.models.window_controller.config import Config
from forge.models.window_controller.coupling import build_coupling
from forge.models.window_controller.foot import build_foot, build_foot_assembly
from forge.models.window_controller.housing import build_housing


def test_coupling_sockets_and_pilots():
    part = build_coupling()
    points = [(0, 0, z) for z in (1, 11.9, 12.1, 19.9, 20.1, 30)]
    points += [(-1.8, 0, 1), (-1.5, 0, 1), (3.1, 0, 1), (3.3, 0, 1)]
    points += [
        (4.5 * math.cos(math.radians(a)), 4.5 * math.sin(math.radians(a)), z)
        for z in (25, 30)
        for a in range(0, 360, 15)
    ]
    points += [(x, 0, z) for z in (6, 25.5) for x in (-8, 5.2)]
    assert [part.is_inside(p) for p in points] == (
        [False, False, True, True, False, False]
        + [True, False, False, True]
        + [v for _ in range(12) for v in (False, True)]
        + [False] * 24
        + [False, True, False, True]
    )
    assert part.is_valid and len(part.solids()) == 1


def test_varied_coupling():
    part = build_coupling(Config(coupling={"shaft_tip_gap": 3, "motor_clearance": 0.1}))
    assert [part.is_inside(p) for p in [(0, 0, 12.1), (0, 0, 15.1), (3.15, 0, 1)]] == [True, False, True]
    assert part.bounding_box().max.Z == pytest.approx(26)


def test_bracket_and_foot_holes():
    b = Rot(-90, 0, 0) * Pos(0, -110, -37) * build_bracket()
    f = Rot(-90, 0, 0) * Pos(0, -110, -43) * build_foot()
    assert [b.is_inside((x, y, z)) for x in (-58, 58) for y, z in [(-3, 12), (-34, -70), (-34, -80), (-34, -50)]] == [
        True,
        False,
        False,
        True,
    ] * 2
    assert [f.is_inside((0, -40, z)) for z in (-85, -80, -75, -70, -65, -60)] == [
        False,
        False,
        False,
        False,
        False,
        True,
    ]
    assert all(p.is_valid and len(p.solids()) == 1 for p in (b, f))


@pytest.mark.parametrize(
    "config",
    [
        Config(),
        Config(
            panel={"shelf_position": 50, "shelf_thickness": 8},
            housing={"angle": 30},
            perfboard={"height": 25, "hole_spacing_z": 15, "floor_clearance": 5},
            openings={"button_y": 18, "button_z": 15, "button_outer_diameter": 12, "jack_y": 23},
        ),
    ],
)
def test_assembly_placement_and_names(config):
    housing, panel, bracket, left, right, coupling = build(config)
    assert PART_NAMES == ("housing", "panel", "bracket", "left_foot", "right_foot", "coupling")
    assert all(p.is_valid and len(p.solids()) == 1 for p in (housing, panel, bracket, left, right, coupling))
    assert all(
        (a & b).volume == pytest.approx(0, abs=1e-6) for a, b in ((housing, bracket), (bracket, left), (bracket, right))
    )
    for foot, x in ((left, -58), (right, 58)):
        assert foot.bounding_box().center().X == pytest.approx(x)
    angle = math.radians(config.housing.angle)
    p = config.panel
    assert (panel & coupling).volume == pytest.approx(0, abs=1e-6)
    t = p.shelf_position + p.shelf_thickness / 2
    if config == Config():
        assert config.motor.shaft.projection_estimate - p.shelf_thickness == 8
    point = (
        p.shaft_x,
        t * math.cos(angle) + p.shaft_height * math.sin(angle),
        config.housing.height - t * math.sin(angle) + p.shaft_height * math.cos(angle),
    )
    axis = (point[0], point[1] + math.cos(angle), point[2] - math.sin(angle))
    assert not coupling.is_inside(axis)
    assert coupling.is_inside((axis[0] + 8, axis[1], axis[2]))


def test_varied_restraint_tracks_shared_holes():
    config = Config(
        interfaces={
            "restraint": {
                "attachment_height": 14,
                "rail_hole_upper_depth": 68,
                "rail_hole_lower_depth": 78,
            }
        }
    )
    b = Rot(-90, 0, 0) * Pos(0, -110, -37) * build_bracket(config)
    f = Rot(-90, 0, 0) * Pos(0, -110, -43) * build_foot(config)
    assert [b.is_inside((x, y, z)) for x in (-58, 58) for y, z in ((-3, 14), (-34, -68), (-34, -78))] == [
        True,
        False,
        False,
    ] * 2
    assert [f.is_inside((0, -40, z)) for z in (-68, -78)] == [False, False]


def test_rejects_coupling_without_socket_walls():
    with pytest.raises(ValueError):
        build_coupling(Config(coupling={"diameter": 9, "motor_end_diameter": 8}))


@pytest.mark.parametrize(
    "restraint",
    [
        {"arm_width": 136},
        {"attachment_height": 19},
        {"attachment_height": 1},
    ],
)
def test_bracket_rejects_holes_outside_crossbar(restraint):
    with pytest.raises(ValueError):
        build_bracket(Config(interfaces={"restraint": restraint}))


def test_rejects_motor_socket_exiting_narrow_outer_diameter():
    with pytest.raises(ValueError):
        build_coupling(Config(crank={"tip_diameter": 4}, coupling={"diameter": 6, "motor_end_diameter": 20}))


def test_small_crank_pilot_reaches_socket_without_cutting_opposite_wall():
    part = build_coupling(Config(crank={"tip_diameter": 4}))
    assert [part.is_inside((x, 0, 25.5)) for x in (-8, -3, -2.5, 2.5, 5)] == [False, False, False, True, True]


def test_motor_socket_must_fit_at_end_of_partial_taper():
    with pytest.raises(ValueError):
        build_coupling(
            Config(
                crank={"tip_diameter": 4},
                coupling={"diameter": 5, "motor_end_diameter": 8, "motor_socket_depth": 3, "taper_length": 4},
            )
        )


def test_motor_socket_may_end_before_narrow_taper_end():
    part = build_coupling(
        Config(
            crank={"tip_diameter": 4},
            coupling={"diameter": 5, "motor_end_diameter": 20, "motor_socket_depth": 1, "taper_length": 4},
        )
    )
    assert part.is_valid and len(part.solids()) == 1
    assert [part.is_inside((x, 0, 0.5)) for x in (-9, -7, -3)] == [False, False, False]


def test_motor_end_tapers_from_20_to_22_and_crank_body_stays_22():
    coupling = build_coupling()
    # Probe just inside and outside each radius, avoiding the socket and pilots.
    sections = [(0.001, 10.00025), (2, 10.5), (4, 11), (28, 11)]
    assert [coupling.is_inside((radius + offset, 0, z)) for z, radius in sections for offset in (-0.01, 0.01)] == [
        True,
        False,
        True,
        False,
        True,
        False,
        True,
        False,
    ]


def test_assembled_motor_taper_begins_at_downstream_shelf_face():
    config = Config()
    _, panel, _, _, _, coupling = build(config)
    p = config.panel
    angle = math.radians(config.housing.angle)
    face = p.shelf_position + p.shelf_thickness / 2

    def point(x, distance):
        t = face + distance
        return (
            p.shaft_x + x,
            t * math.cos(angle) + p.shaft_height * math.sin(angle),
            config.housing.height - t * math.sin(angle) + p.shaft_height * math.cos(angle),
        )

    assert [panel.is_inside(point(8, d)) for d in (-0.1, 0.1)] == [True, False]
    assert [
        coupling.is_inside(point(x, d)) for d, x in ((-0.1, 8), (0.1, 8), (0.1, 10.1), (2, 10.4), (2, 10.6), (28, 10.9))
    ] == [False, True, False, True, False, True]
    assert (panel & coupling).volume == pytest.approx(0, abs=1e-6)


@pytest.mark.parametrize("radius", [1, 2])
def test_bracket_free_crossbar_edge_is_rounded(radius):
    c = Config(exterior_radius=radius)
    b = build_bracket_assembly(c)
    r = c.interfaces.restraint
    assert [b.is_inside((0, -r.crossbar_thickness + d, r.crossbar_height - d)) for d in (0.05, radius * 0.8)] == [
        False,
        True,
    ]


@pytest.mark.parametrize("radius", [0.5, 2])
def test_foot_pad_and_housing_ear_contact_areas_remain_flat(radius):
    c = Config(exterior_radius=radius)
    r, h = c.interfaces.restraint, c.housing
    foot = build_foot_assembly(c)
    housing = build_housing(c)
    y = -r.arm_length - r.jaw_thickness + r.foot_length
    z = -r.foot_bottom_depth + r.foot_thickness
    assert [foot.is_inside((0, y - d, z - d)) for d in (0.05, 0.2)] == [True, True]
    assert [
        housing.is_inside(
            (sign * (h.width / 2 - h.extension_width / 2), h.depth + h.extension_length - d, h.extension_height - d)
        )
        for sign in (-1, 1)
        for d in (0.05, 0.2)
    ] == [True] * 4


def test_bracket_preserves_washer_seat_at_increased_attachment_height():
    c = Config(interfaces={"restraint": {"attachment_height": 15}})
    part = build_bracket_assembly(c)
    r = c.interfaces.restraint
    assert [
        part.is_inside((x, -r.crossbar_thickness + 0.001, r.attachment_height + dz))
        for x, _ in c.restraint_attachment_centers
        for dz in (4.4, -4.4)
    ] == [True] * 4


@pytest.mark.parametrize("radius", [0.5, 2])
def test_coupling_crank_end_outer_rim_is_rounded_without_changing_socket(radius):
    c = Config(exterior_radius=radius)
    part = build_coupling(c)
    z = c.coupling.length
    outer = c.coupling.diameter / 2
    assert [part.is_inside((outer - d, 0, z - d)) for d in (0.05, radius * 0.8)] == [False, True]
    assert not part.is_inside((0, 0, z - 0.1))


@pytest.mark.parametrize("restraint", [{"attachment_height": 15.5}, {"attachment_diameter": 9}])
def test_bracket_rejects_configuration_without_washer_seat(restraint):
    config = Config(interfaces={"restraint": restraint})
    with pytest.raises(ValueError, match="washer seat|crossbar"):
        build_bracket_assembly(config)


@pytest.mark.parametrize(
    "config",
    [
        Config(),
        Config(exterior_radius=0.5, panel={"shelf_thickness": 3}),
        Config(
            exterior_radius=1,
            panel={"shelf_position": 50, "shelf_thickness": 8},
            housing={"angle": 30},
            perfboard={"height": 25, "hole_spacing_z": 15, "floor_clearance": 5},
            openings={"button_y": 18, "button_z": 15, "button_outer_diameter": 12, "jack_y": 23},
        ),
    ],
)
def test_rounded_shelf_assembly_preserves_motor_and_coupling_clearance(config):
    housing, panel, _, _, _, coupling = build(config)
    p, m = config.panel, config.motor
    face = p.shelf_position - p.shelf_thickness / 2
    transform = Pos(0, 0, config.housing.height) * Rot(-config.housing.angle, 0, 0)
    motor = (
        transform
        * Pos(p.shaft_x - m.envelope_negative_x_from_shaft, 0, p.shaft_height - m.envelope_below_shaft)
        * Box(m.envelope_length, face, m.envelope_height, align=(Align.MIN, Align.MIN, Align.MIN))
    )
    assert [(panel & other).volume for other in (housing, motor, coupling)] == pytest.approx([0, 0, 0], abs=1e-6)
    assert all(part.is_valid and len(part.solids()) == 1 for part in (housing, panel, coupling))
