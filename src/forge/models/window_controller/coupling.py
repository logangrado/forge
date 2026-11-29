import math

from build123d import Align, Box, Cone, Cylinder, Part, Pos, Rot, fillet

from forge.models.window_controller.config import Config


def _validate_sockets(config: Config) -> None:
    """Require exterior material around the socket envelopes."""
    c = config.coupling
    taper_fraction = min(c.motor_socket_depth / c.taper_length, 1)
    diameter_at_bottom = c.motor_end_diameter + (c.diameter - c.motor_end_diameter) * taper_fraction
    if (
        min(c.motor_end_diameter, diameter_at_bottom) <= config.motor_socket_diameter
        or c.diameter <= config.crank_socket_relief_diameter
    ):
        raise ValueError("Coupling sockets must fit within the exterior")


def _build_exterior(config: Config) -> Part:
    """Create the tapered motor end and cylindrical body."""
    c = config.coupling
    a = (Align.CENTER, Align.CENTER, Align.MIN)
    part = Cone(c.motor_end_diameter / 2, c.diameter / 2, c.taper_length, align=a)
    return part + Pos(0, 0, c.taper_length) * Cylinder(c.diameter / 2, c.length - c.taper_length, align=a)


def _round_crank_end(part: Part, config: Config) -> Part:
    """Round only the free outer crank-end rim, retaining both socket openings."""
    c = config.coupling
    wall = (c.diameter - config.crank_socket_relief_diameter) / 2
    radius = min(config.exterior_radius, wall / 3, c.crank_socket_depth / 3, (c.length - c.taper_length) / 3)
    edges = [edge for edge in part.edges() if math.isclose(edge.center().Z, c.length, abs_tol=1e-7)]
    if len(edges) != 1:
        raise ValueError("Expected one outer crank-end rim")
    return fillet(edges, radius)


def _cut_motor_socket(part: Part, config: Config) -> Part:
    """Cut the D-shaped motor socket from the motor end."""
    c, s = config.coupling, config.motor.shaft
    radius = config.motor_socket_diameter / 2
    flat = s.diameter / 2 - s.flat_to_opposite - c.motor_clearance
    motor = Cylinder(radius, c.motor_socket_depth, align=(Align.CENTER, Align.CENTER, Align.MIN)) & Pos(
        flat, -radius - 1, 0
    ) * Box(radius - flat + 1, 2 * radius + 2, c.motor_socket_depth, align=(Align.MIN, Align.MIN, Align.MIN))
    return part - motor


def _cut_crank_socket(part: Part, config: Config) -> Part:
    """Cut the crank spline and smooth entrance relief."""
    c, crank = config.coupling, config.crank
    start = c.motor_socket_depth + c.shaft_tip_gap
    a = (Align.CENTER, Align.CENTER, Align.MIN)
    root = config.crank_root_diameter / 2
    part -= Pos(0, 0, start) * Cylinder(root + c.crank_clearance, c.crank_socket_depth, align=a)
    for tooth in range(crank.tooth_count):
        part -= (
            Rot(0, 0, tooth * 360 / crank.tooth_count)
            * Pos(root - c.crank_clearance - 0.05, 0, start)
            * Box(
                crank.tooth_depth + 2 * c.crank_clearance + 0.05,
                crank.tooth_width + 2 * c.crank_clearance,
                c.crank_socket_depth,
                align=(Align.MIN, Align.CENTER, Align.MIN),
            )
        )
    return part - Pos(0, 0, c.length - c.entrance_relief_depth) * Cylinder(
        config.crank_socket_relief_diameter / 2, c.entrance_relief_depth, align=a
    )


def _cut_pilots(part: Part, config: Config) -> Part:
    """Cut radial pilots from negative X into each socket, retaining the far wall."""
    c = config.coupling
    start = c.motor_socket_depth + c.shaft_tip_gap
    root_radius = config.crank_root_diameter / 2 + c.crank_clearance
    crank_end = -min(3, root_radius * 0.75)
    pilot_start = -max(c.diameter, c.motor_end_diameter) / 2 - 1
    for z, end in ((c.motor_socket_depth / 2, 0), (start + c.crank_socket_depth / 2, crank_end)):
        part -= (
            Pos(pilot_start, 0, z)
            * Rot(0, 90, 0)
            * Cylinder(c.pilot_diameter / 2, end - pilot_start, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
    return part


def build_coupling(config: Config = Config()) -> Part:
    """Build the coupling upright, with the motor socket on the XY plane."""
    _validate_sockets(config)
    part = _round_crank_end(_build_exterior(config), config)
    part = _cut_motor_socket(part, config)
    part = _cut_crank_socket(part, config)
    return _cut_pilots(part, config)
