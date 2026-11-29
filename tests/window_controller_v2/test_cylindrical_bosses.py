import math

import pytest
from build123d import Align, Cylinder, Plane, Pos, Rot, Vector

from forge.models.window_controller.config import Config
from forge.models.window_controller.housing import build_housing
from forge.models.window_controller.panel import build_panel
from forge.support import wall_support


@pytest.mark.parametrize("side", [-1, 1])
def test_angled_cylinder_support_follows_curved_underside(side):
    boss = Pos(side * 7, 10, 20) * Rot(-30, 0, 0) * Cylinder(4, 7, align=(Align.CENTER, Align.CENTER, Align.MAX))
    support = wall_support(boss, Plane(origin=(side * 10, 0, 0), z_dir=(-side, 0, 0)))
    assert support.is_valid and len(support.solids()) == 1
    assert [support.is_inside((side * x, 10, z)) for x, z in ((8, 10), (8, 11), (9, 9), (9, 10))] == [
        False,
        True,
        False,
        True,
    ]
    assert not support.is_inside((side * 8, 14, 10))
    assert (support.bounding_box().max.X if side == 1 else support.bounding_box().min.X) == pytest.approx(side * 10)


def test_rear_boss_supports_meet_floor_without_extending_below_it():
    c = Config()
    part = build_housing(c)
    for x, z in c.restraint_attachment_centers:
        assert part.is_inside((x, 3.2, c.housing.floor + 0.1))
        assert not part.is_inside((x, 6, -0.1))
    assert part.is_valid and len(part.solids()) == 1


def test_panel_bosses_have_web_support_and_blind_pilots():
    c = Config()
    part = build_housing(c)
    h, f = c.housing, c.interfaces.panel_fasteners
    angle = math.radians(h.angle)
    for x, t in c.panel_fastener_centers:
        side = math.copysign(1, x)
        place = Pos(x, t * math.cos(angle), h.height - t * math.sin(angle)) * Rot(-h.angle, 0, 0)
        web_point = (place * Pos(side * 1.8, -4.3, -3)).position
        support_point = (place * Pos(side * 1.8, -4.3, -6.9)).position + Vector(0, 0, -0.2)
        assert [
            part.is_inside(point)
            for point in (
                web_point,
                support_point,
                (place * Pos(0, 0, -1)).position,
                (place * Pos(0, 0, -f.pilot_depth - 0.2)).position,
            )
        ] == [True, True, False, True]
    assert part.is_valid and len(part.solids()) == 1


def test_panel_boss_has_circular_cross_section():
    c = Config()
    part = build_housing(c)
    h, f = c.housing, c.interfaces.panel_fasteners
    x, t = c.panel_fastener_centers[0]
    angle = math.radians(h.angle)
    place = Pos(x, t * math.cos(angle), h.height - t * math.sin(angle)) * Rot(-h.angle, 0, 0)
    outer = place * Cylinder(h.pad_width / 2 - 0.1, 0.1, align=(Align.CENTER, Align.CENTER, Align.MAX))
    hole = place * Cylinder(f.pilot_diameter / 2, 0.1, align=(Align.CENTER, Align.CENTER, Align.MAX))
    assert (part & outer).volume == pytest.approx(outer.volume - hole.volume, abs=1e-4)


@pytest.mark.parametrize(
    "values",
    [
        {"housing": {"angle": 30}, "perfboard": {"height": 25, "hole_spacing_z": 15, "floor_clearance": 5}},
        {"interfaces": {"restraint": {"attachment_pilot_depth": 12}}},
    ],
)
def test_rejects_new_boss_interference_with_existing_hardware(values):
    with pytest.raises(ValueError, match="Hardware footprint"):
        build_housing(Config(**values))


def test_changed_angle_and_hardware_positions_build_without_interference():
    c = Config(
        housing={"angle": 30},
        perfboard={"height": 25, "hole_spacing_z": 15, "floor_clearance": 5},
        openings={"button_y": 18, "button_z": 13, "jack_y": 16, "jack_z": 10},
    )
    part = build_housing(c)
    assert part.is_valid and len(part.solids()) == 1


@pytest.mark.parametrize(
    "config",
    [
        Config(),
        Config(
            housing={"angle": 30},
            perfboard={"height": 25, "hole_spacing_z": 15, "floor_clearance": 5},
            openings={"button_y": 18, "button_z": 15, "button_outer_diameter": 12, "jack_y": 23},
            interfaces={"panel_fasteners": {"top_inset": 12, "bottom_inset": 10}},
        ),
    ],
)
def test_panel_holes_align_with_blind_pilots_and_keep_material_margin(config):
    housing, panel = build_housing(config), build_panel(config)
    h, f = config.housing, config.interfaces.panel_fasteners
    angle = math.radians(h.angle)
    for x, t in config.panel_fastener_centers:
        place = Pos(x, t * math.cos(angle), h.height - t * math.sin(angle)) * Rot(-h.angle, 0, 0)
        margin = place * Cylinder(
            f.pilot_diameter / 2 + h.pad_margin - 0.01,
            f.pilot_depth + h.pad_margin - 0.01,
            align=(Align.CENTER, Align.CENTER, Align.MAX),
        )
        pilot = place * Cylinder(f.pilot_diameter / 2, f.pilot_depth, align=(Align.CENTER, Align.CENTER, Align.MAX))
        assert (margin - pilot - housing).volume == pytest.approx(0, abs=1e-5)
        assert [panel.is_inside((x, t, h)) for h in (0.1, config.panel.thickness - 0.1)] == [False, False]
        assert [
            housing.is_inside((place * Pos(0, 0, -depth)).position)
            for depth in (0.1, f.pilot_depth - 0.1, f.pilot_depth + 0.2)
        ] == [False, False, True]
    assert housing.is_valid and len(housing.solids()) == 1


def test_lower_boss_preserves_front_wall_and_floor():
    config = Config()
    housing = build_housing(config)
    assert [
        housing.is_inside(point)
        for point in (
            (63, 49.9, 14),
            (60, 49.9, 14),
            (63, 49, 4),
            (63, 48, 1),
            (63, 50.1, 14),
        )
    ] == [True, True, True, True, False]


@pytest.mark.parametrize("fasteners", [{"top_inset": 3}, {"bottom_inset": 2}])
def test_rejects_fasteners_too_close_to_either_end(fasteners):
    with pytest.raises(ValueError):
        build_housing(Config(interfaces={"panel_fasteners": fasteners}))
