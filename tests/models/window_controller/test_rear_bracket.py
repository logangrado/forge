import pytest

from forge.models.window_controller.bracket import build_bracket_assembly
from forge.models.window_controller.config import Config
from forge.models.window_controller.housing import build_housing
from tests.models.window_controller.assembly import build


@pytest.mark.parametrize("width,rail,arm", [(136, 3, 20), (150, 4, 24)])
def test_rear_pilots_bracket_and_feet_follow_housing(width, rail, arm):
    c = Config(housing={"width": width, "side_rail": rail}, interfaces={"restraint": {"arm_width": arm}})
    housing, _, bracket, left, right, _ = build(c)
    assert c.restraint_attachment_centers == (
        (-width / 2 + c.housing.pad_width / 2, 12),
        (width / 2 - c.housing.pad_width / 2, 12),
    )
    assert c.restraint_arm_centers == (-width / 2 + arm / 2, width / 2 - arm / 2)
    assert (bracket.bounding_box().min.X, bracket.bounding_box().max.X) == pytest.approx((-width / 2, width / 2))
    assert tuple(f.bounding_box().center().X for f in (left, right)) == pytest.approx(c.restraint_arm_centers)
    for x, z in c.restraint_attachment_centers:
        assert [housing.is_inside((x, y, z)) for y in (0.1, 7.9, 8.1)] == [False, False, True]
        assert [bracket.is_inside((x + dx, -3, z)) for dx in (0, 1.6, 1.8)] == [False, False, True]
    for x in c.restraint_arm_centers:
        assert [bracket.is_inside((x, -34, z)) for z in (-70, -80, -50)] == [False, False, True]


def test_rear_pilot_depth_is_configurable_and_blind():
    c = Config(
        interfaces={"restraint": {"attachment_pilot_depth": 12}},
        openings={"button_y": 16, "button_z": 25, "jack_y": 16, "jack_z": 22},
    )
    part = build_housing(c)
    x, z = c.restraint_attachment_centers[0]
    assert [part.is_inside((x, y, z)) for y in (11.9, 12.1)] == [False, True]


@pytest.mark.parametrize("pad_width", [8.9, 9])
def test_nine_mm_washer_seat_boundary(pad_width):
    c = Config(housing={"pad_width": pad_width})
    if pad_width < 9:
        with pytest.raises(ValueError, match="washer seat"):
            build_bracket_assembly(c)
    else:
        assert build_bracket_assembly(c).is_valid


@pytest.mark.parametrize("restraint", [{"attachment_pilot_depth": 50}, {"attachment_pilot_diameter": 9}])
def test_rejects_rear_pilot_without_surrounding_pad(restraint):
    with pytest.raises(ValueError):
        build_housing(Config(interfaces={"restraint": restraint}))
