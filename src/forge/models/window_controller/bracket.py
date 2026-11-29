import math

from build123d import Align, Box, Cylinder, Part, Pos, Rot, fillet

from forge.models.window_controller.config import Config

BRACKET_PRINT_LOCATION = Pos(0, 110, 37) * Rot(90, 0, 0)


def _build_frame(config: Config) -> Part:
    """Join the crossbar, arms and rails in assembly coordinates."""
    r = config.interfaces.restraint
    part = Pos(0, -r.crossbar_thickness, 0) * Box(
        config.housing.width, r.crossbar_thickness, r.crossbar_height, align=(Align.CENTER, Align.MIN, Align.MIN)
    )
    for x in config.restraint_arm_centers:
        part += Pos(x, -r.arm_length, 0) * Box(
            r.arm_width, r.arm_length, r.arm_thickness, align=(Align.CENTER, Align.MIN, Align.MIN)
        )
        part += Pos(x, -r.arm_length, -r.rail_depth) * Box(
            r.arm_width, r.rail_thickness, r.rail_depth, align=(Align.CENTER, Align.MIN, Align.MIN)
        )
    return part


def _round_crossbar(part: Part, config: Config) -> Part:
    """Round the free upper rear edge, away from the housing contact face."""
    r = config.interfaces.restraint
    washer_radius = 4.5
    top_clearance = r.crossbar_height - r.attachment_height - washer_radius
    if (
        top_clearance <= 0
        or r.attachment_diameter >= 2 * washer_radius
        or config.housing.pad_width / 2 < washer_radius
        or r.attachment_height - washer_radius <= r.arm_thickness
    ):
        raise ValueError("Crossbar must provide a flat 9 mm washer seat")
    radius = min(config.exterior_radius, r.crossbar_thickness / 3, r.crossbar_height / 3, top_clearance)
    edges = [
        edge
        for edge in part.edges()
        if math.isclose(edge.center().Y, -r.crossbar_thickness, abs_tol=1e-7)
        and math.isclose(edge.center().Z, r.crossbar_height, abs_tol=1e-7)
    ]
    if len(edges) != 1:
        raise ValueError("Expected one free crossbar top edge")
    return fillet(edges, radius)


def _cut_holes(part: Part, config: Config) -> Part:
    """Cut the crossbar clearance holes and rail pilots."""
    r = config.interfaces.restraint
    for x, z in config.restraint_attachment_centers:
        part -= (
            Pos(x, -r.crossbar_thickness, z)
            * Rot(-90, 0, 0)
            * Cylinder(r.attachment_diameter / 2, r.crossbar_thickness, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
    for x in config.restraint_arm_centers:
        for depth in (r.rail_hole_upper_depth, r.rail_hole_lower_depth):
            part -= (
                Pos(x, -r.arm_length, -depth)
                * Rot(-90, 0, 0)
                * Cylinder(r.rail_pilot_diameter / 2, r.rail_thickness, align=(Align.CENTER, Align.CENTER, Align.MIN))
            )
    return part


def build_bracket_assembly(config: Config = Config()) -> Part:
    """Build the bracket in housing-relative assembly coordinates."""
    r = config.interfaces.restraint
    radius = r.attachment_diameter / 2
    if (
        r.arm_width >= config.housing.width
        or config.housing.pad_width / 2 <= radius
        or not radius < r.attachment_height < r.crossbar_height - radius
    ):
        raise ValueError("Attachment holes must fit within the crossbar")
    return _cut_holes(_round_crossbar(_build_frame(config), config), config)


def build_bracket(config: Config = Config()) -> Part:
    """Build the bracket in the v1 print orientation."""
    return BRACKET_PRINT_LOCATION * build_bracket_assembly(config)
