import math

from build123d import Align, Box, Cylinder, Part, Plane, Polygon, Pos, Rot, extrude

from forge.models.window_controller.config import Config
from forge.models.window_controller.fasteners import panel_boss
from forge.models.window_controller.openings import cut_side_openings, seam_notch, validate_openings
from forge.models.window_controller.profile import (
    build_exterior_profile,
    build_rounded_footprint,
    validate_vertical_corner_clearance,
    vertical_corner_radius,
)
from forge.support import wall_support


def _validate_panel_pilots(config: Config) -> None:
    """Ensure panel pilots and their material margins fit inside the pads."""
    housing = config.housing
    height = housing.height
    fasteners = config.interfaces.panel_fasteners
    angle = math.radians(housing.angle)
    sine, cosine = math.sin(angle), math.cos(angle)
    radius = fasteners.pilot_diameter / 2
    if housing.pad_width / 2 < radius + housing.pad_margin:
        raise ValueError("Panel boss must contain the pilot margin")
    if not (
        radius + housing.pad_margin <= fasteners.side_inset
        and fasteners.side_inset + radius + housing.pad_margin <= housing.pad_width
    ):
        raise ValueError("Panel pilots must fit within the reinforced pads")
    if not (
        radius + housing.pad_margin < min(fasteners.top_inset, fasteners.bottom_inset)
        and fasteners.top_inset + fasteners.bottom_inset < config.panel_length - 2 * (radius + housing.pad_margin)
    ):
        raise ValueError("Panel pilots must have distinct centers on the slope")
    radius += housing.pad_margin
    # t measures along the slope from the top of the rear wall. Project the
    # cylinder's depth and radius onto the body axes to check its extremities.
    for _, t in config.panel_fastener_centers:
        if t * cosine - (fasteners.pilot_depth + housing.pad_margin) * sine - radius * cosine <= 0:
            raise ValueError("Panel pilot exits the rear wall")
        if t * cosine + radius * cosine >= housing.depth:
            raise ValueError("Panel pilot exits the front wall")
        if height - t * sine - (fasteners.pilot_depth + housing.pad_margin) * cosine - radius * sine <= 0:
            raise ValueError("Panel pilot exits the bottom")


def _validate_restraint_holes_and_ears(config: Config) -> None:
    """Ensure restraint holes and mounting ears stay within the end walls."""
    housing = config.housing
    height = housing.height
    restraint = config.interfaces.restraint
    angle = math.radians(housing.angle)
    rear_radius = restraint.attachment_pilot_diameter / 2
    if (
        housing.pad_width / 2 < rear_radius + housing.pad_margin
        or housing.pad_width / 2 - rear_radius - housing.pad_margin < vertical_corner_radius(config)
        or restraint.attachment_pilot_depth + housing.pad_margin >= housing.depth
        or restraint.attachment_height - rear_radius - housing.pad_margin <= housing.floor
        or restraint.attachment_height + rear_radius + housing.pad_margin
        >= height - (restraint.attachment_pilot_depth + housing.pad_margin) * math.tan(angle)
    ):
        raise ValueError("Restraint pilots must remain blind within the reinforced pads")
    if housing.extension_width * 2 >= housing.width:
        raise ValueError("Housing ears must not overlap")
    if housing.extension_height > housing.short_height:
        raise ValueError("Housing ears must not rise above the slope")
    if housing.extension_height == housing.short_height:
        raise ValueError("Housing ear fillet requires clearance below the slope")


def _build_shell(config: Config) -> Part:
    """Extrude the sloped side profile and hollow it into an open box.

    The profile is sketched on the YZ plane (local x = depth, y = height) and
    extruded along X across the housing width.
    """
    housing = config.housing
    height = housing.height
    profile = Plane.YZ * Polygon(
        (0, 0),
        (housing.depth, 0),
        (housing.depth, housing.short_height),
        (0, height),
        align=None,
    )
    outer = Pos(-housing.width / 2, 0, 0) * extrude(profile, amount=housing.width)
    footprint = build_rounded_footprint(config)
    radius = vertical_corner_radius(config)
    for x in (-housing.width / 2, housing.width / 2 - housing.extension_width):
        footprint += Pos(x, housing.depth - radius, 0) * Box(
            housing.extension_width,
            radius,
            housing.extension_height,
            align=(Align.MIN, Align.MIN, Align.MIN),
        )
    outer &= footprint
    interior = Pos(0, housing.end_wall, housing.floor) * Box(
        housing.width - 2 * housing.side_rail,
        housing.depth - 2 * housing.end_wall,
        height,
        align=(Align.CENTER, Align.MIN, Align.MIN),
    )
    return outer - interior


def _overlap(a: Part, b: Part) -> bool:
    a_bounds, b_bounds = a.bounding_box(), b.bounding_box()
    if any(
        amin >= bmax - 1e-7 or bmin >= amax - 1e-7
        for amin, amax, bmin, bmax in zip(a_bounds.min, a_bounds.max, b_bounds.min, b_bounds.max, strict=True)
    ):
        return False
    intersection = a & b
    return intersection is not None and intersection.volume > 1e-7


def _add_fastener_pads(body: Part, config: Config) -> Part:
    housing = config.housing
    f = config.interfaces.panel_fasteners
    r = config.interfaces.restraint
    board = config.perfboard
    margin = housing.pad_margin
    angle = math.radians(housing.angle)
    envelope = build_rounded_footprint(config) & build_exterior_profile(config)
    pads = []
    panel_webs = []
    panel_holes = []
    rear_holes = []
    for x, t in config.panel_fastener_centers:
        placement = Pos(x, t * math.cos(angle), housing.height - t * math.sin(angle)) * Rot(-housing.angle, 0, 0)
        boss, _, web, _ = panel_boss(config, x, t)
        pads.append(boss & envelope)
        panel_webs.append(web & envelope if web is not None else None)
        panel_holes.append(
            placement
            * Cylinder(
                f.pilot_diameter / 2 + margin,
                f.pilot_depth + margin,
                align=(Align.CENTER, Align.CENTER, Align.MAX),
            )
        )
    for x, z in config.restraint_attachment_centers:
        pads.append(
            (
                Pos(x, 0, z)
                * Rot(-90, 0, 0)
                * Cylinder(
                    housing.pad_width / 2,
                    r.attachment_pilot_depth + margin,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
            )
            & envelope
        )
        rear_holes.append(
            Pos(x, 0, z)
            * Rot(-90, 0, 0)
            * Cylinder(
                r.attachment_pilot_diameter / 2 + margin,
                r.attachment_pilot_depth + margin,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
        )
    board_envelope = Pos(0, housing.end_wall + board.standoff_height, housing.floor + board.floor_clearance) * Box(
        board.width,
        0.001,
        board.height,
        align=(Align.CENTER, Align.MIN, Align.MIN),
    )
    standoffs = [
        Pos(x, housing.end_wall, z)
        * Rot(-90, 0, 0)
        * Cylinder(
            board.boss_diameter / 2,
            board.standoff_height,
            align=(Align.CENTER, Align.CENTER, Align.MIN),
        )
        for x, z in config.perfboard_standoff_centers
    ]
    if any(
        web is not None and _overlap(web, pad)
        for index, web in enumerate(panel_webs)
        for other, pad in enumerate(pads)
        if other != index
    ):
        raise ValueError("Panel boss webs must clear other fastener pads")
    if any(_overlap(pad, board_envelope) for pad in pads):
        raise ValueError("Perfboard must clear fastener pads")
    if any(_overlap(pad, boss) for pad in pads for boss in standoffs):
        raise ValueError("Perfboard standoffs must clear fastener pads")
    if any(_overlap(panel, rear) for panel in panel_holes for rear in rear_holes):
        raise ValueError("Panel and restraint pilot margins must not overlap")
    for pad in pads:
        body += pad
    return body


def _add_wall_supports(body: Part, config: Config) -> Part:
    h, board, openings = config.housing, config.perfboard, config.openings
    fasteners = config.interfaces.panel_fasteners
    restraint = config.interfaces.restraint
    supports = []
    features = []
    for x, t in config.panel_fastener_centers:
        boss, cylinder, web, wall = panel_boss(config, x, t)
        features.append(boss)
        if h.pad_width / 2 + fasteners.side_inset > h.side_rail:
            support = wall_support(cylinder, wall, h.support_angle)
            if web is not None and (cylinder.center() - wall.origin).dot(wall.z_dir) > 1e-7:
                support = support.fuse(wall_support(web, wall, h.support_angle))
            supports.append((len(features) - 1, support, False))
    for x, z in config.perfboard_standoff_centers:
        boss = (
            Pos(x, h.end_wall, z)
            * Rot(-90, 0, 0)
            * Cylinder(board.boss_diameter / 2, board.standoff_height, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
        features.append(boss)
        supports.append(
            (
                len(features) - 1,
                wall_support(boss, Plane(origin=(0, h.end_wall, 0), z_dir=(0, 1, 0)), h.support_angle),
                False,
            )
        )

    for x, z in config.restraint_attachment_centers:
        boss = (
            Pos(x, 0, z)
            * Rot(-90, 0, 0)
            * Cylinder(
                h.pad_width / 2,
                restraint.attachment_pilot_depth + h.pad_margin,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
        )
        features.append(boss)
        support = wall_support(boss, Plane(origin=(0, h.end_wall, 0), z_dir=(0, 1, 0)), h.support_angle)
        floor_clip = Pos(0, 0, h.floor) * Box(
            h.width * 2, h.depth * 2, h.height * 2, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        supports.append((len(features) - 1, support & floor_clip, True))

    obstacles = [
        (
            "perfboard",
            Pos(0, h.end_wall + board.standoff_height, h.floor + board.floor_clearance)
            * Box(board.width, 0.001, board.height, align=(Align.CENTER, Align.MIN, Align.MIN)),
        ),
        ("seam notch", Pos(0, 0, h.height) * Rot(-h.angle, 0, 0) * seam_notch(config)),
    ]
    for sign, y, z, diameter in (
        (1, openings.jack_y, openings.jack_z, openings.jack_outer_diameter),
        (-1, openings.button_y, openings.button_z, openings.button_outer_diameter),
    ):
        depth = max(h.pad_width, h.side_rail)
        obstacles.append(
            (
                "hardware openings",
                Pos(sign * (h.width / 2 - depth / 2), y, z) * Rot(0, 90, 0) * Cylinder(diameter / 2, depth + 2),
            )
        )
    for x, z in config.restraint_attachment_centers:
        obstacles.append(
            (
                "restraint pilots",
                Pos(x, 0, z)
                * Rot(-90, 0, 0)
                * Cylinder(
                    restraint.attachment_pilot_diameter / 2 + h.pad_margin,
                    restraint.attachment_pilot_depth + h.pad_margin,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                ),
            )
        )
    for index, support, rear in supports:
        if any(_overlap(support, feature) for i, feature in enumerate(features) if i != index):
            raise ValueError("Wall supports must clear other pads and standoffs")
        if not rear and support.bounding_box().min.Z <= h.floor + 1e-7:
            raise ValueError("Wall supports must clear the floor")
        for name, obstacle in obstacles:
            if (
                rear
                and name == "restraint pilots"
                and abs(support.bounding_box().center().X - obstacle.bounding_box().center().X) < 1e-7
            ):
                continue
            if _overlap(support, obstacle):
                raise ValueError(f"Wall supports must clear {name}")
        body += support
    return body


def _add_ears(body: Part, config: Config) -> Part:
    """Attach mounting ears flush with the front face, extending past it."""
    housing = config.housing
    for x in (-housing.width / 2, housing.width / 2 - housing.extension_width):
        body += Pos(x, housing.depth, 0) * Box(
            housing.extension_width,
            housing.extension_length,
            housing.extension_height,
            align=(Align.MIN, Align.MIN, Align.MIN),
        )
    return body


def _cut_panel_pilots(body: Part, config: Config) -> Part:
    """Cut pilot holes perpendicular to the sloped panel at each fastener center."""
    housing = config.housing
    fasteners = config.interfaces.panel_fasteners
    angle = math.radians(housing.angle)
    sine, cosine = math.sin(angle), math.cos(angle)
    radius = fasteners.pilot_diameter / 2
    height = housing.height
    # Cylinders start at the panel surface (align MAX along local Z) and extend
    # inward by pilot_depth; Rot(-angle) tips local Z off the global vertical so
    # the holes follow the slope's normal.
    for x, t in config.panel_fastener_centers:
        body -= (
            Pos(x, t * cosine, height - t * sine)
            * Rot(-housing.angle, 0, 0)
            * Cylinder(radius, fasteners.pilot_depth, align=(Align.CENTER, Align.CENTER, Align.MAX))
        )
    return body


def _cut_rear_holes(body: Part, config: Config) -> Part:
    """Cut blind restraint pilots into the rear of the side rails."""
    restraint = config.interfaces.restraint
    rear_radius = restraint.attachment_pilot_diameter / 2
    for x, z in config.restraint_attachment_centers:
        body -= (
            Pos(x, 0, z)
            * Rot(-90, 0, 0)
            * Cylinder(rear_radius, restraint.attachment_pilot_depth, align=(Align.CENTER, Align.CENTER, Align.MIN))
        )
    return body


def _validate_perfboard(config: Config) -> None:
    housing, board = config.housing, config.perfboard
    radius = board.boss_diameter / 2
    board_top = housing.floor + board.floor_clearance + board.height
    board_y = housing.end_wall + board.standoff_height
    if (
        board.width >= housing.width - 2 * housing.side_rail
        or board_y >= housing.depth - housing.end_wall
        or board_top >= housing.height - board_y * math.tan(math.radians(housing.angle))
    ):
        raise ValueError("Perfboard must fit inside housing below the slope")
    if (
        board.pilot_diameter >= board.boss_diameter
        or board.pilot_depth > board.standoff_height
        or board.hole_spacing_x + board.pilot_diameter >= board.width
        or board.hole_spacing_z + board.pilot_diameter >= board.height
        or board.hole_spacing_x <= board.boss_diameter
        or board.hole_spacing_z <= board.boss_diameter
    ):
        raise ValueError("Perfboard standoffs and blind pilots must fit")
    for x, z in config.perfboard_standoff_centers:
        if (
            abs(x) + radius >= housing.width / 2 - housing.side_rail
            or z - radius <= housing.floor
            or z + radius >= housing.height - board_y * math.tan(math.radians(housing.angle))
        ):
            raise ValueError("Perfboard standoffs must fit inside housing")
        for hole_x, hole_z in config.restraint_attachment_centers:
            if math.hypot(x - hole_x, z - hole_z) <= radius + config.interfaces.restraint.attachment_pilot_diameter / 2:
                raise ValueError("Perfboard standoffs must clear restraint holes")


def _add_perfboard_standoffs(body: Part, config: Config) -> Part:
    board = config.perfboard
    for x, z in config.perfboard_standoff_centers:
        placement = Pos(x, config.housing.end_wall, z) * Rot(-90, 0, 0)
        body += placement * Cylinder(
            board.boss_diameter / 2, board.standoff_height, align=(Align.CENTER, Align.CENTER, Align.MIN)
        )
        body -= (
            placement
            * Pos(0, 0, board.standoff_height)
            * Cylinder(board.pilot_diameter / 2, board.pilot_depth, align=(Align.CENTER, Align.CENTER, Align.MAX))
        )
    return body


def _validate_housing(config: Config) -> None:
    """Apply all geometric feasibility checks before building."""
    validate_vertical_corner_clearance(config)
    _validate_panel_pilots(config)
    _validate_restraint_holes_and_ears(config)
    _validate_perfboard(config)
    validate_openings(config)


def build_housing(config: Config) -> Part:
    """Build the shell, ears, standoffs, panel pilots, and restraint holes."""
    _validate_housing(config)
    part = _build_shell(config) & build_exterior_profile(config)
    part = _add_fastener_pads(part, config)
    part = _add_wall_supports(part, config)
    part = _add_ears(part, config)
    part = _add_perfboard_standoffs(part, config)
    part = _cut_panel_pilots(part, config)
    part = _cut_rear_holes(part, config)
    part = cut_side_openings(part, config)
    part -= Pos(0, 0, config.housing.height) * Rot(-config.housing.angle, 0, 0) * seam_notch(config)
    return part
