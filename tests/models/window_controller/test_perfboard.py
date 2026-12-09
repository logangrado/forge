import pytest
from build123d import Align, Box, Pos

from forge.models.window_controller.config import Config
from forge.models.window_controller.housing import build_housing
from tests.models.window_controller.assembly import build


def test_perfboard_standoffs_are_blind_and_fused_to_rear_wall():
    config = Config()
    shape = build_housing(config)
    assert config.perfboard_standoff_centers == ((-39.5, 11.75), (-39.5, 47.25), (39.5, 11.75), (39.5, 47.25))
    for x, z in config.perfboard_standoff_centers:
        assert [shape.is_inside((x, y, z)) for y in (0.5, 2.9, 3.1, 7.9, 8.1)] == [True, True, False, False, False]
        assert [shape.is_inside((x + 1.5, y, z)) for y in (3.1, 7.9, 8.1)] == [True, True, False]
    assert shape.is_valid and len(shape.solids()) == 1


def test_standoffs_have_printable_supports_between_curved_undersides_and_rear_wall():
    config = Config()
    shape = build_housing(config)
    for x, z in config.perfboard_standoff_centers:
        assert [shape.is_inside((x, 5, z + offset)) for offset in (-3, -4, -5.5)] == [True, True, False]


@pytest.mark.parametrize(
    "config",
    [
        Config(),
        Config(
            housing={"width": 150, "angle": 30, "side_rail": 4},
            perfboard={"width": 90, "height": 25, "hole_spacing_x": 70, "hole_spacing_z": 15, "floor_clearance": 5},
            openings={"button_y": 18, "button_z": 15, "button_outer_diameter": 12, "jack_y": 23},
        ),
    ],
)
def test_board_fit_envelope_clears_built_panel_and_restraint_projection(config):
    housing, panel, *_ = build(config)
    board = config.perfboard
    envelope = Pos(
        0, config.housing.end_wall + board.standoff_height + 0.005, config.housing.floor + board.floor_clearance
    ) * Box(board.width, 0.01, board.height, align=(Align.CENTER, Align.CENTER, Align.MIN))
    assert (envelope & housing).volume == pytest.approx(0, abs=1e-7)
    assert (envelope & panel).volume == pytest.approx(0, abs=1e-7)
    assert (
        abs(config.restraint_attachment_centers[0][0]) - config.interfaces.restraint.attachment_diameter / 2
        > board.width / 2
    )


def test_perfboard_centers_follow_configured_board_and_floor():
    config = Config(
        housing={"width": 150, "floor": 4},
        perfboard={
            "width": 90,
            "height": 48,
            "hole_spacing_x": 70,
            "hole_spacing_z": 30,
            "floor_clearance": 2,
            "standoff_height": 4,
            "pilot_depth": 4,
        },
    )
    shape = build_housing(config)
    assert config.perfboard_standoff_centers == ((-35, 15), (-35, 45), (35, 15), (35, 45))
    assert shape.is_inside((-33.5, 6.9, 15))
    assert not shape.is_inside((-33.5, 7.1, 15))


@pytest.mark.parametrize(
    "values",
    [
        {"housing": {"width": 100}},
        {"housing": {"angle": 30}},
        {"housing": {"depth": 16}},
        {"perfboard": {"floor_clearance": 0.1, "hole_spacing_z": 50}},
        {"perfboard": {"pilot_depth": 5.1}},
        {"perfboard": {"pilot_diameter": 4.7}},
        {"perfboard": {"hole_spacing_x": 88}},
    ],
)
def test_rejects_perfboard_that_cannot_fit_or_standoffs_that_intersect(values):
    with pytest.raises(ValueError):
        build_housing(Config(**values))
