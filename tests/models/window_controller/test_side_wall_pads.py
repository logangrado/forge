import math

import pytest
from build123d import Align, Cylinder, Pos, Rot

from forge.models.window_controller.config import Config
from forge.models.window_controller.housing import build_housing


@pytest.mark.parametrize(
    "housing,board,openings",
    [
        ({}, {}, {}),
        (
            {"width": 140, "angle": 30, "side_rail": 4},
            {"height": 25, "hole_spacing_z": 15, "floor_clearance": 5},
            {"button_y": 18, "button_z": 15, "button_outer_diameter": 12, "jack_y": 23},
        ),
    ],
)
def test_local_pads_support_complete_blind_panel_pilots(housing, board, openings):
    c = Config(housing=housing, perfboard=board, openings=openings)
    part = build_housing(c)
    h, f = c.housing, c.interfaces.panel_fasteners
    angle = math.radians(h.angle)
    for x, t in c.panel_fastener_centers:
        placement = Pos(x, t * math.cos(angle), h.height - t * math.sin(angle)) * Rot(-h.angle, 0, 0)
        pilot = placement * Cylinder(f.pilot_diameter / 2, f.pilot_depth, align=(Align.CENTER, Align.CENTER, Align.MAX))
        sleeve = placement * Cylinder(
            f.pilot_diameter / 2 + h.pad_margin,
            f.pilot_depth + h.pad_margin,
            align=(Align.CENTER, Align.CENTER, Align.MAX),
        )
        assert (part & pilot).volume == pytest.approx(0, abs=1e-5)
        assert (part & sleeve).volume == pytest.approx(sleeve.volume - pilot.volume, abs=1e-4)
    assert len(part.solids()) == 1
    assert not part.is_inside((h.width / 2 - h.side_rail - 1, h.depth / 2, h.floor + 2))


@pytest.mark.parametrize("depth", [8, 12])
def test_rear_pilots_have_material_around_the_entire_blind_cylinders(depth):
    openings = {"button_y": 16, "button_z": 25, "jack_y": 16, "jack_z": 22} if depth == 12 else {}
    c = Config(interfaces={"restraint": {"attachment_pilot_depth": depth}}, openings=openings)
    part = build_housing(c)
    r = c.interfaces.restraint
    for x, z in c.restraint_attachment_centers:
        place = Pos(x, 0, z) * Rot(-90, 0, 0)
        hole = place * Cylinder(
            r.attachment_pilot_diameter / 2, r.attachment_pilot_depth, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        sleeve = place * Cylinder(
            r.attachment_pilot_diameter / 2 + c.housing.pad_margin,
            r.attachment_pilot_depth + c.housing.pad_margin,
            align=(Align.CENTER, Align.CENTER, Align.MIN),
        )
        assert (part & hole).volume == pytest.approx(0, abs=1e-5)
        assert (part & sleeve).volume == pytest.approx(sleeve.volume - hole.volume, abs=1e-4)


@pytest.mark.parametrize(
    "config",
    [
        {"housing": {"pad_width": 7}},
        {"interfaces": {"panel_fasteners": {"side_inset": 1.3}}},
        {"housing": {"pad_width": 68}},
        {"interfaces": {"restraint": {"attachment_height": 50}}},
        {"housing": {"width": 100}, "interfaces": {"restraint": {"attachment_pilot_depth": 4}}},
        {"housing": {"width": 120}, "perfboard": {"width": 100, "hole_spacing_x": 98.2}},
    ],
)
def test_rejects_unsupported_or_colliding_pads(config):
    with pytest.raises(ValueError):
        build_housing(Config(**config))


def test_panel_clearance_and_housing_pilots_share_their_normal_axes():
    from tests.models.window_controller.assembly import build

    c = Config()
    housing, panel, *_ = build(c)
    h, f = c.housing, c.interfaces.panel_fasteners
    angle = math.radians(h.angle)
    for x, t in c.panel_fastener_centers:
        placement = Pos(x, t * math.cos(angle), h.height - t * math.sin(angle)) * Rot(-h.angle, 0, 0)
        opening = placement * Cylinder(
            f.clearance_diameter / 2, c.panel.thickness, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        assert (panel & opening).volume == pytest.approx(0, abs=1e-5)
        assert housing.is_inside(
            (
                x,
                t * math.cos(angle) - (f.pilot_depth + 0.5) * math.sin(angle),
                h.height - t * math.sin(angle) - (f.pilot_depth + 0.5) * math.cos(angle),
            )
        )
    assert (panel & housing).volume == pytest.approx(0, abs=1e-7)


def test_pads_leave_thin_wall_between_them_and_stay_inside_exterior():
    from build123d import Box

    from forge.models.window_controller.profile import build_exterior_profile, build_rounded_footprint

    c = Config()
    h = c.housing
    part = build_housing(c)
    for sign in (-1, 1):
        assert [part.is_inside((sign * (h.width / 2 - d), 25, 10)) for d in (1, 2.9, 3.1, 8)] == [
            True,
            True,
            False,
            False,
        ]
        for x, t in c.panel_fastener_centers:
            if x * sign > 0:
                y = t * math.cos(math.radians(h.angle))
                z = h.height - t * math.sin(math.radians(h.angle)) - 3
                assert part.is_inside((sign * (h.width / 2 - h.side_rail - 0.2), y, z))
    upper = Pos(0, 0, h.extension_height + 0.01) * Box(
        h.width + 2, h.depth, h.height, align=(Align.CENTER, Align.MIN, Align.MIN)
    )
    exterior = build_exterior_profile(c) & build_rounded_footprint(c)
    assert ((part & upper) - exterior).volume == pytest.approx(0, abs=1e-6)


def test_changed_pad_width_repositions_rear_pilots_but_not_arms():
    from tests.models.window_controller.assembly import build

    c = Config(housing={"width": 150, "side_rail": 4, "pad_width": 11})
    housing, panel, bracket, left, right, _ = build(c)
    assert c.restraint_attachment_centers == ((-69.5, 12), (69.5, 12))
    assert c.restraint_arm_centers == (-65, 65)
    assert (bracket.bounding_box().min.X, bracket.bounding_box().max.X) == pytest.approx((-75, 75))
    assert all(f.bounding_box().min.X >= -75 and f.bounding_box().max.X <= 75 for f in (left, right))
    assert (housing & panel).volume == pytest.approx(0, abs=1e-7)
