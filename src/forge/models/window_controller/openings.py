import math

from build123d import Align, Box, Cylinder, Part, Pos, Rot

from forge.models.window_controller.config import Config
from forge.models.window_controller.fasteners import panel_boss
from forge.models.window_controller.profile import vertical_corner_radius


def seam_notch(config: Config) -> Part:
    """Return the housing-side notch cutter in panel-local coordinates."""
    h, o = config.housing, config.openings
    return Pos(h.width / 2 - h.side_rail / 2, o.notch_t, -o.notch_height / 2) * Box(
        h.side_rail + 2, o.notch_length, o.notch_height
    )


def validate_openings(config: Config) -> None:
    """Reject footprints that leave the wall or intersect reinforced fastener zones."""
    h, o = config.housing, config.openings
    r = config.interfaces.restraint
    angle = math.radians(h.angle)
    sine, cosine = math.sin(angle), math.cos(angle)
    margin = h.pad_margin
    corner = vertical_corner_radius(config)
    if (o.notch_t - o.notch_length / 2) * cosine - o.notch_height * sine <= h.end_wall + corner or (
        o.notch_t + o.notch_length / 2
    ) * cosine >= h.depth - h.end_wall - corner:
        raise ValueError("Seam notch must clear end walls and corners")
    for x, t in config.panel_fastener_centers:
        if x > 0 and abs(t - o.notch_t) <= o.notch_length / 2 + max(h.pad_width / 2, 4.5):
            raise ValueError("Seam notch must clear panel pads and washer seats")

    pads = []
    for x, t in config.panel_fastener_centers:
        boss, _, _, _ = panel_boss(config, x, t)
        pads.append(boss)
    for x, z in config.restraint_attachment_centers:
        pads.append(
            Pos(x, 0, z)
            * Rot(-90, 0, 0)
            * Cylinder(
                h.pad_width / 2, r.attachment_pilot_depth + margin, align=(Align.CENTER, Align.CENTER, Align.MIN)
            )
        )

    notch = Pos(0, 0, h.height) * Rot(-h.angle, 0, 0) * seam_notch(config)
    board = config.perfboard
    board_face = Pos(0, h.end_wall + board.standoff_height, h.floor + board.floor_clearance) * Box(
        board.width, 0.001, board.height, align=(Align.CENTER, Align.MIN, Align.MIN)
    )
    standoffs = [
        Pos(x, h.end_wall, z)
        * Rot(-90, 0, 0)
        * Cylinder(board.boss_diameter / 2, board.standoff_height, align=(Align.CENTER, Align.CENTER, Align.MIN))
        for x, z in config.perfboard_standoff_centers
    ]
    if any((notch & obstacle).volume > 1e-7 for obstacle in [*pads, board_face, *standoffs]):
        raise ValueError("Seam notch must clear pads, perfboard and standoffs")

    for sign, y, z, diameter, outer in (
        (1, o.jack_y, o.jack_z, o.jack_diameter, o.jack_outer_diameter),
        (-1, o.button_y, o.button_z, o.button_diameter, o.button_outer_diameter),
    ):
        radius = outer / 2
        if diameter > outer:
            raise ValueError("Hardware footprint must cover its hole")
        if (
            y - radius <= h.end_wall + corner
            or y + radius >= h.depth - h.end_wall - corner
            or z - radius <= h.floor
            or (h.height - y * math.tan(angle) - z) * cosine <= radius
        ):
            raise ValueError("Hardware footprint must clear wall edges and sloped seam")
        depth = max(h.pad_width, h.side_rail)
        footprint = Pos(sign * (h.width / 2 - depth / 2), y, z) * Rot(0, 90, 0) * Cylinder(radius, depth + 2)
        if any((footprint & pad).volume > 1e-7 for pad in pads):
            raise ValueError("Hardware footprint must clear reinforced fastener pads")
        if any((footprint & obstacle).volume > 1e-7 for obstacle in [board_face, *standoffs, notch]):
            raise ValueError("Hardware footprint must clear the board, standoffs and seam notch")


def cut_side_openings(part: Part, config: Config) -> Part:
    """Cut the side hardware bores through the housing walls."""
    h, o = config.housing, config.openings
    for sign, y, z, diameter in (
        (1, o.jack_y, o.jack_z, o.jack_diameter),
        (-1, o.button_y, o.button_z, o.button_diameter),
    ):
        part -= (
            Pos(sign * (h.width / 2 - h.side_rail / 2), y, z) * Rot(0, 90, 0) * Cylinder(diameter / 2, h.side_rail + 2)
        )
    return part
