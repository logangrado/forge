import math

import pytest
from pydantic import ValidationError

from forge.models.window_controller.config import Config
from forge.models.window_controller.coupling import build_coupling


def test_motor_clearance_changes_only_motor_socket():
    standard = build_coupling()
    loose = build_coupling(Config(coupling={"motor_clearance": 0.4}))
    assert [[part.is_inside((x, 0, 1)) for x in (3.3, -1.8)] for part in (standard, loose)] == [
        [True, True],
        [False, False],
    ]
    points = [(0, 0, z) for z in (11.8, 12.1, 19.8, 20.1, 30.8)]
    points += [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), 25) for r in (4.5, 4.9) for a in (0, 15)]
    assert [loose.is_inside(point) for point in points] == [False, True, True, False, False, False, True, True, True]


@pytest.mark.parametrize("field", ["shaft_tip_gap", "motor_clearance"])
@pytest.mark.parametrize("value", [0, -1, float("inf"), float("-inf"), float("nan")])
def test_invalid_coupling_dimensions_are_rejected(field, value):
    with pytest.raises(ValidationError):
        Config(coupling={field: value})


def test_pilots_are_centered_and_leave_opposite_walls_intact():
    part = build_coupling()
    points = [(-8, 0, z) for z in (4.5, 5.3, 6, 6.7, 7.5, 24, 24.8, 25.5, 26.2, 27)]
    points += [(-8, 0, z) for z in (12.5, 19.5)]
    points += [(x, 0, z) for z, xs in ((6, (3.4, 10.9)), (25.5, (5.2, 10.9))) for x in xs]
    assert [part.is_inside(point) for point in points] == [True, False, False, False, True] * 2 + [True] * 6


def test_crank_entrance_relief_removes_teeth_only_near_end():
    part = build_coupling()
    points = [
        (4.5 * math.cos(math.radians(a)), 4.5 * math.sin(math.radians(a)), z)
        for z in (30, 28.5)
        for a in (0, 90, 180, 15, 105, 195)
    ]
    assert [part.is_inside(point) for point in points] == [False] * 9 + [True] * 3
