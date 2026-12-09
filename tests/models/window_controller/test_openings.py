import pytest
from build123d import Box, Cylinder, Pos, Rot

from forge.models.window_controller.config import Config
from forge.models.window_controller.housing import build_housing
from forge.models.window_controller.panel import build_panel
from tests.models.window_controller.assembly import build


def test_default_openings_cut_walls_and_housing_side_of_seam():
    c = Config()
    housing, panel, *_ = build(c)
    h, o = c.housing, c.openings
    for sign, y, z, diameter in (
        (1, o.jack_y, o.jack_z, o.jack_diameter),
        (-1, o.button_y, o.button_z, o.button_diameter),
    ):
        hole = (
            Pos(sign * (h.width / 2 - h.side_rail / 2), y, z) * Rot(0, 90, 0) * Cylinder(diameter / 2, h.side_rail + 2)
        )
        assert (housing & hole).volume == pytest.approx(0, abs=1e-6)
        assert [housing.is_inside((sign * (h.width / 2 - d), y, z)) for d in (-1, 1, 2.9, 3.1)] == [
            False,
            False,
            False,
            False,
        ]
        assert housing.is_inside((sign * (h.width / 2 - 1), y, z + diameter / 2 + 0.5))
        assert not housing.is_inside((sign * (h.width / 2 - h.side_rail - 0.2), y, z + diameter / 2 + 0.5))
    transform = Pos(0, 0, h.height) * Rot(-h.angle, 0, 0)
    opening = (
        transform
        * Pos(h.width / 2 - h.side_rail / 2, o.notch_t, -o.notch_height / 2)
        * Box(h.side_rail + 2, o.notch_length, o.notch_height)
    )
    assert (housing & opening).volume == pytest.approx(0, abs=1e-6)
    assert (panel & opening).volume == pytest.approx(0, abs=1e-6)
    assert (housing & panel).volume == pytest.approx(0, abs=1e-7)
    assert all(p.is_valid and len(p.solids()) == 1 for p in (housing, panel))
    for local_t, local_z, expected in (
        (-4.9, -4.9, False),
        (4.9, -0.1, False),
        (-5.1, -4.9, True),
        (5.1, -0.1, True),
        (0, -5.1, True),
    ):
        point = (transform * Pos(h.width / 2 - 1, o.notch_t + local_t, local_z)).position
        assert housing.is_inside(point) is expected
    for local_z in (0.1, 1, 2):
        point = (transform * Pos(h.width / 2 - 1, o.notch_t, local_z)).position
        assert panel.is_inside(point)


def test_configurable_openings_are_cut_in_independent_parts():
    c = Config(
        openings={
            "jack_y": 27,
            "jack_z": 13,
            "jack_diameter": 7,
            "button_y": 19,
            "button_z": 25,
            "button_diameter": 11,
            "notch_t": 34,
            "notch_length": 8,
            "notch_height": 4,
        }
    )
    h = build_housing(c)
    p = build_panel(c)
    assert not h.is_inside((67, 27, 13))
    assert not h.is_inside((-67, 19, 25))
    assert p.is_inside((67, 34, 1))
    assert h.is_valid and p.is_valid


@pytest.mark.parametrize(
    "values",
    [
        {"jack_y": 2},
        {"button_z": 8},
        {"button_y": 5},
        {"jack_z": 40},
        {"notch_t": 15},
        {"notch_t": 1},
        {"notch_height": 70},
        {"jack_diameter": 11},
        {"button_outer_diameter": 10},
        {"jack_y": 12, "jack_z": 10},
        {"jack_y": 15, "jack_z": 40},
        {"jack_y": 8, "jack_z": 12},
        {"button_y": 12, "button_z": 15},
    ],
)
def test_rejects_openings_without_clearance(values):
    with pytest.raises(ValueError):
        build_housing(Config(openings=values))
    with pytest.raises(ValueError):
        build_panel(Config(openings=values))
