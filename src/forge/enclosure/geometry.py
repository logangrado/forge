from solid2 import cube, cylinder, rotate, translate

from .config import EnclosureConfig, cutout_bounds, fastener_positions, resolved_mounts

# Extend cutters by 0.01 mm to avoid coincident Boolean faces.
EPSILON = 0.01


def _build_shell(width, depth, height, wall_thickness, floor_thickness):
    return cube([width, depth, height]) - translate([wall_thickness, wall_thickness, floor_thickness])(
        cube([width - 2 * wall_thickness, depth - 2 * wall_thickness, height])
    )


def _build_standoff(mount):
    return cylinder(d=mount.screw_diameter + 2 * mount.wall_thickness, h=mount.height) - translate(
        [0, 0, mount.height - mount.pilot_depth]
    )(cylinder(d=mount.screw_diameter - mount.pilot_allowance, h=mount.pilot_depth + EPSILON))


def _build_lid_boss(diameter, height, pilot_diameter, pilot_depth):
    return cylinder(d=diameter, h=height) - translate([0, 0, height - pilot_depth])(
        cylinder(d=pilot_diameter, h=pilot_depth + EPSILON)
    )


def _build_cutout(cutout, *, wall_thickness):
    a, z, b, top = cutout_bounds(cutout)
    return translate([a, -EPSILON, z])(cube([b - a, wall_thickness + 2 * EPSILON, top - z]))


def _build_lid_blank(width, depth, thickness):
    return cube([width, depth, thickness])


def _build_lid_clearance_hole(diameter, thickness):
    return translate([0, 0, -EPSILON])(cylinder(d=diameter, h=thickness + 2 * EPSILON))


def build_box(config: EnclosureConfig):
    c = EnclosureConfig.model_validate(config.model_dump())
    solid = _build_shell(c.width, c.depth, c.height, c.wall_thickness, c.floor_thickness)
    holes = []
    for x, y in fastener_positions(c.width, c.depth, c.wall_thickness, c.lid_boss_diameter):
        solid += translate([x, y, c.floor_thickness])(
            _build_lid_boss(
                c.lid_boss_diameter,
                c.height - c.floor_thickness,
                c.lid_screw_diameter - c.lid_pilot_allowance,
                c.lid_pilot_depth,
            )
        )
        holes.append(
            translate([x, y, c.height - c.lid_pilot_depth])(
                cylinder(d=c.lid_screw_diameter - c.lid_pilot_allowance, h=c.lid_pilot_depth + EPSILON)
            )
        )
    for x, y, m in resolved_mounts(c.components):
        solid += translate([x, y, c.floor_thickness])(_build_standoff(m))
        holes.append(
            translate([x, y, c.floor_thickness + m.height - m.pilot_depth])(
                cylinder(d=m.screw_diameter - m.pilot_allowance, h=m.pilot_depth + EPSILON)
            )
        )
    for cutout in c.cutouts:
        cutter = _build_cutout(cutout, wall_thickness=c.wall_thickness)
        if cutout.wall == "BACK":
            cutter = translate([c.width, c.depth, 0])(rotate([0, 0, 180])(cutter))
        elif cutout.wall == "LEFT":
            cutter = translate([0, c.depth, 0])(rotate([0, 0, -90])(cutter))
        elif cutout.wall == "RIGHT":
            cutter = translate([c.width, 0, 0])(rotate([0, 0, 90])(cutter))
        holes.append(cutter)
    for hole in holes:
        solid -= hole
    return solid


def build_lid(config: EnclosureConfig):
    config = EnclosureConfig.model_validate(config.model_dump())
    solid = _build_lid_blank(config.width, config.depth, config.lid_thickness)
    for x, y in fastener_positions(config.width, config.depth, config.wall_thickness, config.lid_boss_diameter):
        solid -= translate([x, y, 0])(
            _build_lid_clearance_hole(config.lid_screw_diameter + config.lid_clearance_allowance, config.lid_thickness)
        )
    return solid
