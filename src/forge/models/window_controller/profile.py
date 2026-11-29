import math

from build123d import Align, Box, Part, Plane, Polygon, Pos, extrude, fillet

from forge.models.window_controller.config import Config


def build_exterior_profile(config: Config) -> Part:
    """Make the assembled outer envelope used to trim both mating parts."""
    h = config.housing
    angle = math.radians(h.angle)
    top_offset = config.panel.thickness / math.cos(angle)
    rear_setback = config.upper_profile_radius * math.tan((math.pi / 2 + angle) / 2)
    front_setback = config.exterior_radius * math.tan((math.pi / 2 - angle) / 2)
    if (rear_setback + front_setback) * math.cos(angle) >= h.depth:
        raise ValueError("The upper profile and front radius must fit the housing")
    if rear_setback >= h.height + top_offset or front_setback >= h.short_height + top_offset:
        raise ValueError("The upper profile and front radius must fit the walls")
    # At the inner rear wall, the roundover must remain above the panel seam.
    seam_above_center = rear_setback - top_offset - h.end_wall * math.tan(angle)
    if (
        h.end_wall < config.upper_profile_radius
        and seam_above_center > 0
        and math.hypot(config.upper_profile_radius - h.end_wall, seam_above_center) >= config.upper_profile_radius
    ):
        raise ValueError("The upper profile radius must not open the rear wall")
    top_rear = h.height + top_offset
    top_front = h.short_height + top_offset
    outline = Plane.YZ * Polygon((0, -1), (h.depth, -1), (h.depth, top_front), (0, top_rear), align=None)
    envelope = Pos(-h.width / 2 - 1, 0, 0) * extrude(outline, amount=h.width + 2)
    rear = [e for e in envelope.edges() if abs(e.center().Y) < 1e-7 and abs(e.center().Z - top_rear) < 1e-7]
    envelope = fillet(rear, config.upper_profile_radius)
    front = [e for e in envelope.edges() if abs(e.center().Y - h.depth) < 1e-7 and abs(e.center().Z - top_front) < 1e-7]
    return fillet(front, config.exterior_radius)


def vertical_corner_radius(config: Config) -> float:
    """Limit vertical rounding to the thickness of both walls."""
    h = config.housing
    return min(config.exterior_radius, h.end_wall, h.side_rail, h.depth / 3, h.width / 3)


def validate_vertical_corner_clearance(config: Config) -> None:
    """Keep panel fasteners away from rounded corners."""
    h = config.housing
    f = config.interfaces.panel_fasteners
    r = vertical_corner_radius(config)
    angle = math.radians(h.angle)
    hole_radius = max(f.pilot_diameter / 2 + h.pad_margin, f.clearance_diameter / 2)
    if f.side_inset - hole_radius < r:
        for _, t in config.panel_fastener_centers:
            y = t * math.cos(angle)
            if (
                y - f.pilot_depth * math.sin(angle) - hole_radius < r
                or y + config.panel.thickness * math.sin(angle) + hole_radius > h.depth - r
            ):
                raise ValueError("Panel fasteners must clear the corner roundover")


def build_rounded_footprint(config: Config) -> Part:
    """Bound the assembled shell and panel with matching vertical corners."""
    h = config.housing
    radius = vertical_corner_radius(config)
    footprint = Pos(0, 0, -1) * Box(
        h.width,
        h.depth,
        h.height + config.panel.thickness / math.cos(math.radians(h.angle)) + 2,
        align=(Align.CENTER, Align.MIN, Align.MIN),
    )
    vertical = [edge for edge in footprint.edges() if abs(edge.tangent_at(0).Z) > 0.999999]
    return fillet(vertical, radius)
