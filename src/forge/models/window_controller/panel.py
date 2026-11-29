import math

from build123d import Align, Box, Cylinder, Edge, Part, Plane, Polygon, Pos, Rot, extrude, fillet

from forge.models.window_controller.config import Config
from forge.models.window_controller.openings import validate_openings
from forge.models.window_controller.profile import (
    build_exterior_profile,
    build_rounded_footprint,
    validate_vertical_corner_clearance,
)


def _shelf_edge_radius(config: Config) -> float:
    p = config.panel
    return min(config.exterior_radius, p.shelf_height / 3, p.shelf_thickness / 2)


def _roomward_shelf_top_edge(shelf: Part, config: Config) -> Edge:
    p = config.panel
    top = p.thickness - 0.1 + p.shelf_height
    face = p.shelf_position + p.shelf_thickness / 2
    edges = [
        edge
        for edge in shelf.edges()
        if math.isclose(edge.center().Z, top, abs_tol=1e-7)
        and math.isclose(edge.center().Y, face, abs_tol=1e-7)
        and math.isclose(abs(edge.tangent_at(0).X), 1, abs_tol=1e-7)
    ]
    if len(edges) != 1:
        raise ValueError("Expected one roomward shelf top edge")
    return edges[0]


def _round_motor_shelf_edges(shelf: Part, config: Config) -> Part:
    """Round the motor-side top and both right edges without changing the shelf foot."""
    p = config.panel
    radius = _shelf_edge_radius(config)
    left, right = p.shelf_left_x, p.shelf_right_x
    top = p.thickness - 0.1 + p.shelf_height
    face = p.shelf_position - p.shelf_thickness / 2
    block = Pos(left, face, top - radius) * Box(right - left, radius, radius, align=(Align.MIN, Align.MIN, Align.MIN))
    cylinder = Pos((left + right) / 2, face + radius, top - radius) * Rot(0, 90, 0) * Cylinder(radius, right - left)
    shelf -= block - cylinder
    for side in (-1, 1):
        y = p.shelf_position + side * p.shelf_thickness / 2
        block = Pos(right - radius, min(y, y - side * radius), p.thickness - 0.1) * Box(
            radius, radius, p.shelf_height, align=(Align.MIN, Align.MIN, Align.MIN)
        )
        cylinder = Pos(right - radius, y - side * radius, p.thickness - 0.1) * Cylinder(
            radius, p.shelf_height, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        shelf -= block - cylinder
    return shelf


def _add_motor_shelf(panel: Part, config: Config) -> Part:
    """Add the upright shelf at its panel-local position."""
    left = config.panel.shelf_left_x
    right = config.panel.shelf_right_x
    if not -config.panel_width / 2 <= left < right <= config.panel_width / 2:
        raise ValueError("Shelf and gusset must attach within the panel")
    shelf = Pos((left + right) / 2, config.panel.shelf_position, config.panel.thickness - 0.1) * Box(
        right - left,
        config.panel.shelf_thickness,
        config.panel.shelf_height,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )
    top = config.panel.thickness - 0.1 + config.panel.shelf_height
    edges = [
        edge
        for edge in shelf.edges()
        if any(math.isclose(edge.center().X, side, abs_tol=1e-7) for side in (left, right))
        and math.isclose(edge.center().Z, top, abs_tol=1e-7)
    ]
    if len(edges) != 2:
        raise ValueError("Expected two shelf top end edges")
    top_radius = _shelf_edge_radius(config)
    end_radius = min(config.exterior_radius, config.panel.shelf_height / 3)
    if top_radius == end_radius:
        shelf = fillet([*edges, _roomward_shelf_top_edge(shelf, config)], end_radius)
    else:
        shelf = fillet(edges, end_radius)
        shelf = fillet([_roomward_shelf_top_edge(shelf, config)], top_radius)
    return panel + _round_motor_shelf_edges(shelf, config)


def _add_fastener_holes(panel: Part, config: Config) -> Part:
    """Cut clearance holes aligned with the housing pilots."""
    fasteners = config.interfaces.panel_fasteners
    radius = fasteners.clearance_diameter / 2
    for x, y in config.panel_fastener_centers:
        panel -= Pos(x, y, 0) * Cylinder(radius, config.panel.thickness, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return panel


def _validate_fastener_access(panel: Part, config: Config) -> None:
    """Reject shelf or gusset material obstructing a panel fastener path."""
    height = panel.bounding_box().max.Z - config.panel.thickness
    radius = config.interfaces.panel_fasteners.clearance_diameter / 2
    for x, y in config.panel_fastener_centers:
        path = Pos(x, y, config.panel.thickness) * Cylinder(
            radius, height, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        if (panel & path).volume > 1e-7:
            raise ValueError("Panel fastener access is obstructed by the shelf or gusset")


def _add_support_triangle(panel: Part, config: Config) -> Part:
    """Join the shelf to the panel with a triangular gusset."""
    p = config.panel
    x = p.shaft_x + p.gusset_x_offset
    back = p.shelf_position - p.shelf_thickness / 2 + 0.1
    if (
        p.thickness <= 0.1
        or p.shelf_thickness <= 0.1
        or p.shelf_height <= 0.1
        or back - p.gusset_length < 0
        or back > config.panel_length
        or x < -config.panel_width / 2
        or x + p.gusset_width > config.panel_width / 2
    ):
        raise ValueError("Shelf and gusset must attach within the panel")
    profile = Plane.YZ * Polygon(
        (back - p.gusset_length, p.thickness - 0.1),
        (back, p.thickness - 0.1),
        (back, p.thickness + p.gusset_height),
        align=None,
    )
    gusset = Pos(x, 0, 0) * extrude(profile, amount=p.gusset_width)
    edges = [
        edge
        for edge in gusset.edges()
        if math.isclose(edge.length, math.hypot(p.gusset_length, p.gusset_height + 0.1), abs_tol=1e-7)
        and math.isclose(edge.tangent_at(0).X, 0, abs_tol=1e-7)
    ]
    if len(edges) != 2:
        raise ValueError("Expected two exposed gusset edges")
    gusset = fillet(edges, min(config.exterior_radius, p.gusset_width / 3, p.gusset_height / 3, p.gusset_length / 3))
    return panel + gusset


def _round_support_junctions(panel: Part, config: Config) -> Part:
    """Blend the connected support perimeter and gusset-to-shelf junction together."""
    p = config.panel
    left = p.shelf_left_x
    gusset_right = left + p.gusset_width
    motor_face = p.shelf_position - p.shelf_thickness / 2
    room_face = p.shelf_position + p.shelf_thickness / 2
    motor_clearance = p.shaft_height - config.motor.envelope_below_shaft - p.thickness
    if motor_clearance <= 0:
        raise ValueError("The motor-side shelf junction requires vertical motor clearance")
    gusset_clearance = p.shaft_x - config.motor.envelope_negative_x_from_shaft - gusset_right
    if gusset_clearance <= 0:
        raise ValueError("Gusset junction requires clearance from the motor envelope")
    outer_edges = [
        edge.center().Y
        for edge in panel.edges()
        if math.isclose(edge.center().Z, p.thickness, abs_tol=1e-7)
        and math.isclose(abs(edge.tangent_at(0).X), 1, abs_tol=1e-7)
        and edge.center().Y > room_face
        and edge.length > config.panel_width / 2
    ]
    if not outer_edges:
        raise ValueError("Shelf panel junction requires room for a roundover")
    radius = min(
        config.exterior_radius,
        p.shelf_height / 3,
        (max(outer_edges) - room_face) / 2,
        p.gusset_width / 3,
        p.gusset_height / 3,
        p.gusset_length / 3,
        motor_clearance,
        gusset_clearance,
    )
    if radius <= 0:
        raise ValueError("Shelf panel junction requires room for a roundover")
    tolerance = 1e-7
    perimeter = [
        edge
        for edge in panel.edges()
        if math.isclose(edge.center().Z, p.thickness, abs_tol=tolerance)
        and edge.bounding_box().min.X >= left - tolerance
        and edge.bounding_box().max.X <= p.shelf_right_x + tolerance
        and edge.bounding_box().min.Y >= motor_face + 0.1 - p.gusset_length - tolerance
        and edge.bounding_box().max.Y <= room_face + tolerance
        and len(edge.vertices()) == 2
    ]
    junction = [
        edge
        for edge in panel.edges()
        if math.isclose(edge.center().X, gusset_right, abs_tol=tolerance)
        and math.isclose(edge.center().Y, motor_face, abs_tol=tolerance)
        and edge.center().Z > p.thickness
        and math.isclose(abs(edge.tangent_at(0).Z), 1, abs_tol=tolerance)
    ]
    if not perimeter or len(junction) != 1:
        raise ValueError("Expected connected shelf and gusset junction edges")
    return fillet([*perimeter, *junction], radius)


def _cut_motor_shelf_openings(panel: Part, config: Config) -> Part:
    """Cut the shaft and motor fastener openings through the shelf."""
    p = config.panel
    openings = [(p.shaft_x, p.shaft_height, p.shaft_opening_diameter)]
    openings.extend((x, z, p.shelf_screw_clearance_diameter) for x, z in config.shelf_hole_centers)
    top = p.thickness - 0.1 + p.shelf_height
    rounding = min(config.exterior_radius, p.shelf_height / 3)
    for x, z, diameter in openings:
        radius = diameter / 2
        side_clearance = min(x - p.shelf_left_x, p.shelf_right_x - x) - radius
        top_clearance = top - z - radius
        if (
            side_clearance <= 0
            or p.shelf_right_x - x - radius <= _shelf_edge_radius(config)
            or top_clearance <= _shelf_edge_radius(config)
            or (side_clearance < rounding and top_clearance < rounding)
        ):
            raise ValueError("Motor shelf openings must clear the shelf outline and edge roundover")
        panel -= (
            Pos(x, p.shelf_position, z)
            * Rot(90, 0, 0)
            * Cylinder(diameter / 2, p.shelf_thickness + 2 + 2 * config.exterior_radius)
        )
    return panel


def _round_exposed_panel_sides(panel: Part, config: Config) -> Part:
    """Round the upper side edges, preserving the flat mating face."""
    edges = [
        edge
        for edge in panel.edges()
        if math.isclose(abs(edge.center().X), config.panel_width / 2, abs_tol=1e-7)
        and math.isclose(edge.center().Z, config.panel.thickness, abs_tol=1e-7)
        and edge.length > config.panel_length
    ]
    if len(edges) != 2:
        raise ValueError("Expected two exposed panel side edges")
    return fillet(edges, min(config.exterior_radius, config.panel.thickness / 3))


def build_panel(config: Config = Config()) -> Part:
    """Build the printable panel flat on XY, with its mating face at Z=0."""
    validate_vertical_corner_clearance(config)
    fasteners = config.interfaces.panel_fasteners
    radius = fasteners.clearance_diameter / 2
    if not (radius < fasteners.side_inset < config.panel_width / 2 - radius):
        raise ValueError("Panel clearance holes must fit within the width")
    if fasteners.side_inset - radius <= min(config.exterior_radius, config.panel.thickness / 3):
        raise ValueError("Panel clearance holes must clear the side roundover")
    if not (
        radius < min(fasteners.top_inset, fasteners.bottom_inset)
        and fasteners.top_inset + fasteners.bottom_inset < config.panel_length - 2 * radius
    ):
        raise ValueError("Panel clearance holes must fit within the length")
    angle = math.radians(config.housing.angle)
    front_setback = config.panel.thickness * math.tan(angle) + config.exterior_radius * math.tan(
        (math.pi / 2 - angle) / 2
    )
    if fasteners.bottom_inset <= front_setback + radius:
        raise ValueError("Panel clearance holes must clear the rounded front edge")
    rear = -config.panel.thickness * math.tan(angle)
    panel = Pos(0, rear, 0) * Box(
        config.panel_width,
        config.panel_length - rear,
        config.panel.thickness,
        align=(Align.CENTER, Align.MIN, Align.MIN),
    )

    panel = _round_exposed_panel_sides(panel, config)
    envelope = Rot(config.housing.angle, 0, 0) * Pos(0, 0, -config.housing.height) * build_exterior_profile(config)
    panel &= envelope
    footprint = Rot(config.housing.angle, 0, 0) * Pos(0, 0, -config.housing.height) * build_rounded_footprint(config)
    panel &= footprint
    panel = _add_fastener_holes(panel, config)

    panel = _add_motor_shelf(panel, config)
    panel = _add_support_triangle(panel, config)
    _validate_fastener_access(panel, config)
    panel = _round_support_junctions(panel, config)
    panel = _cut_motor_shelf_openings(panel, config)
    _validate_fastener_access(panel, config)
    validate_openings(config)
    return panel
