import math

import pytest
from pydantic import ValidationError

from forge.models.window_controller.config import Config


def test_default_shared_dimensions():
    config = Config()
    assert (
        config.exterior_radius,
        config.panel_width,
        config.panel_length,
        config.shelf_hole_centers,
        config.panel_fastener_centers,
        config.restraint_attachment_centers,
        config.coupling.length,
        config.motor_socket_diameter,
        config.motor_socket_flat_to_opposite,
        config.crank_root_diameter,
        config.crank_socket_relief_diameter,
    ) == (
        2,
        136,
        pytest.approx(50 / math.cos(math.radians(45))),
        ((-33.5, 12.5), (-33.5, 31.0), (-0.5, 12.5), (-0.5, 31.0)),
        (
            (-63, 15),
            (-63, pytest.approx(50 / math.cos(math.radians(45)) - 6)),
            (63, 15),
            (63, pytest.approx(50 / math.cos(math.radians(45)) - 6)),
        ),
        ((-63.5, 12), (63.5, 12)),
        31,
        6.4,
        4.9,
        pytest.approx(8.1),
        pytest.approx(9.7),
    )


def test_changed_inputs_update_mating_dimensions():
    config = Config(
        housing={"width": 150, "depth": 60, "angle": 30},
        panel={"shaft_x": -20, "shaft_height": 25},
        motor={"bolt_pattern": {"x_offsets": (-8, 22), "z_offsets": (-7, 9)}},
        interfaces={"panel_fasteners": {"side_inset": 6, "top_inset": 12, "bottom_inset": 8}},
        coupling={"motor_socket_depth": 10, "shaft_tip_gap": 9},
    )
    assert (
        config.panel_width,
        config.panel_length,
        config.shelf_hole_centers,
        config.panel_fastener_centers,
        config.restraint_attachment_centers,
        config.coupling.length,
    ) == (
        150,
        pytest.approx(60 / math.cos(math.radians(30))),
        ((-28, 18), (-28, 34), (2, 18), (2, 34)),
        (
            (-69, 12),
            (-69, pytest.approx(60 / math.cos(math.radians(30)) - 8)),
            (69, 12),
            (69, pytest.approx(60 / math.cos(math.radians(30)) - 8)),
        ),
        ((-70.5, 12), (70.5, 12)),
        30,
    )


@pytest.mark.parametrize(
    "values",
    [
        {"motor": {"shaft": {"diameter": 0}}},
        {"motor": {"shaft": {"diameter": 6, "flat_to_opposite": 6}}},
        {"crank": {"tooth_count": 0}},
        {"crank": {"tip_diameter": 9, "tooth_depth": 4.5}},
        {"coupling": {"shaft_tip_gap": 0}},
        {"coupling": {"crank_socket_depth": 2, "entrance_relief_depth": 2}},
        {"motor": {"shaft": {"diameter": float("nan")}}},
        {"exterior_radius": 0},
        {"exterior_radius": -1},
        {"exterior_radius": float("nan")},
        {"unknown": 1},
    ],
)
def test_rejects_invalid_geometry(values):
    with pytest.raises(ValidationError):
        Config(**values)


def test_shelf_clearance_and_motor_shaft_projection_are_not_motor_measurements():
    config = Config()
    assert (
        config.panel.shelf_screw_clearance_diameter,
        config.motor.shaft.projection_estimate,
        config.coupling.motor_socket_depth,
        config.motor.bolt_pattern.model_dump(),
        config.motor.shaft.model_dump(),
    ) == (
        3.4,
        12,
        12,
        {"x_offsets": (-9, 24), "z_offsets": (-8.5, 10)},
        {"diameter": 6, "flat_to_opposite": 4.5, "projection_estimate": 12},
    )


def test_unbuilt_components_do_not_enforce_cross_component_fit():
    config = Config(
        housing={"depth": 40, "angle": 10},
        panel={"shelf_position": 60, "shaft_height": 5},
        interfaces={"panel_fasteners": {"top_inset": 30, "bottom_inset": 30, "side_inset": 10}},
        coupling={"diameter": 9},
    )
    assert (config.panel.shelf_position, config.restraint_attachment_centers, config.coupling.diameter) == (
        60,
        ((-63.5, 12), (63.5, 12)),
        9,
    )
