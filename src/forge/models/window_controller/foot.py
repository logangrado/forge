from build123d import Align, Box, Cylinder, Part, Pos, Rot

from forge.models.window_controller.config import Config

FOOT_PRINT_LOCATION = Pos(0, 110, 43) * Rot(90, 0, 0)


def _build_foot_blank(config: Config) -> Part:
    """Join the upright jaw to the horizontal foot."""
    r = config.interfaces.restraint
    y = -r.arm_length - r.jaw_thickness
    part = Pos(0, y, -r.jaw_bottom_depth) * Box(
        r.arm_width, r.jaw_thickness, r.jaw_height, align=(Align.CENTER, Align.MIN, Align.MIN)
    )
    return part + Pos(0, y, -r.foot_bottom_depth) * Box(
        r.arm_width, r.foot_length, r.foot_thickness, align=(Align.CENTER, Align.MIN, Align.MIN)
    )


def _cut_slots(part: Part, config: Config) -> Part:
    """Cut the two vertical adjustment slots."""
    r = config.interfaces.restraint
    y = -r.arm_length - r.jaw_thickness
    for depth in (r.rail_hole_upper_depth, r.rail_hole_lower_depth):
        for offset in (-r.slot_travel / 2, r.slot_travel / 2):
            part -= (
                Pos(0, y, -depth + offset)
                * Rot(-90, 0, 0)
                * Cylinder(r.slot_diameter / 2, r.jaw_thickness, align=(Align.CENTER, Align.CENTER, Align.MIN))
            )
        part -= Pos(0, y, -depth) * Box(
            r.slot_diameter, r.jaw_thickness, r.slot_travel, align=(Align.CENTER, Align.MIN, Align.CENTER)
        )
    return part


def build_foot_assembly(config: Config = Config()) -> Part:
    """Build one foot centered on its rail at nominal adjustment."""
    return _cut_slots(_build_foot_blank(config), config)


def build_foot(config: Config = Config()) -> Part:
    """Build one foot in the v1 print orientation."""
    return FOOT_PRINT_LOCATION * build_foot_assembly(config)
