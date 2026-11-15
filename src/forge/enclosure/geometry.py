from solid2 import circle, cube, cylinder, linear_extrude, offset, polygon, rotate, square, translate

from .config import EnclosureConfig
from .layout import boss_support_rectangles, cutout_bounds, fastener_positions, resolved_mounts

# Extend cutters by 0.01 mm to avoid coincident Boolean faces.
EPSILON = 0.01


def _profile(width, height, size, style):
    if style == "CHAMFERED":
        return polygon([[size, 0], [width - size, 0], [width, size], [width, height], [0, height], [0, size]])
    bottom = translate([size, size])(offset(r=size)(square([width - 2 * size, height])))
    return bottom + translate([0, size])(square([width, height - size]))


def _footprint(width, depth, size, style):
    if not size:
        return square([width, depth])
    if style == "ROUNDED":
        return offset(r=size)(square([width - 2 * size, depth - 2 * size])).translate([size, size])
    return polygon(
        [
            [size, 0],
            [width - size, 0],
            [width, size],
            [width, depth - size],
            [width - size, depth],
            [size, depth],
            [0, depth - size],
            [0, size],
        ]
    )


def _edged_block(width, depth, height, size, style):
    if not size:
        return cube([width, depth, height])
    footprint = linear_extrude(height)(_footprint(width, depth, size, style))
    xz = translate([0, depth, 0])(rotate([90, 0, 0])(linear_extrude(depth)(_profile(width, height, size, style))))
    yz = rotate([0, 0, 90])(rotate([90, 0, 0])(linear_extrude(width)(_profile(depth, height, size, style))))
    return footprint * xz * yz


def _build_shell(width, depth, height, wall_thickness, floor_thickness, size, style):
    return _edged_block(width, depth, height, size, style) - translate(
        [wall_thickness, wall_thickness, floor_thickness]
    )(_edged_block(width - 2 * wall_thickness, depth - 2 * wall_thickness, height, size, style))


def _build_standoff(mount):
    return cylinder(d=mount.screw_diameter + 2 * mount.wall_thickness, h=mount.height) - translate(
        [0, 0, mount.height - mount.pilot_depth]
    )(cylinder(d=mount.screw_diameter - mount.pilot_allowance, h=mount.pilot_depth + EPSILON))


def _build_lid_boss(diameter, height, pilot_diameter, pilot_depth):
    return cylinder(d=diameter, h=height) - translate([0, 0, height - pilot_depth])(
        cylinder(d=pilot_diameter, h=pilot_depth + EPSILON)
    )


def _build_cutout(cutout, *, wall_thickness, box_height):
    a, z, b, top = cutout_bounds(cutout)
    extra = EPSILON if top == box_height else 0
    return translate([a, -EPSILON, z])(cube([b - a, wall_thickness + 2 * EPSILON, top - z + extra]))


def _build_lid_clearance_hole(diameter, thickness):
    return translate([0, 0, -EPSILON])(cylinder(d=diameter, h=thickness + 2 * EPSILON))


def build_box(config: EnclosureConfig):
    c = EnclosureConfig.model_validate(config.model_dump())
    solid = _build_shell(c.width, c.depth, c.height, c.wall_thickness, c.floor.thickness, c.edges.size, c.edges.style)
    holes = []
    for x, y in fastener_positions(c.width, c.depth, c.wall_thickness, c.lid.fastener.boss_diameter):
        solid += translate([x, y, c.floor.thickness])(
            _build_lid_boss(
                c.lid.fastener.boss_diameter,
                c.height - c.floor.thickness,
                c.lid.fastener.screw_diameter - c.lid.fastener.pilot_allowance,
                c.lid.fastener.pilot_depth,
            )
        )
        r = c.lid.fastener.boss_diameter / 2
        for left, bottom, right, top in boss_support_rectangles(c.width, c.depth, c.wall_thickness, r, x, y):
            solid += translate([left, bottom, c.floor.thickness])(
                cube([right - left, top - bottom, c.height - c.floor.thickness])
            )
        holes.append(
            translate([x, y, c.height - c.lid.fastener.pilot_depth])(
                cylinder(
                    d=c.lid.fastener.screw_diameter - c.lid.fastener.pilot_allowance,
                    h=c.lid.fastener.pilot_depth + EPSILON,
                )
            )
        )
    solid *= _edged_block(c.width, c.depth, c.height, c.edges.size, c.edges.style)
    for x, y, m in resolved_mounts(c):
        solid += translate([x, y, c.floor.thickness])(_build_standoff(m))
        holes.append(
            translate([x, y, c.floor.thickness + m.height - m.pilot_depth])(
                cylinder(d=m.screw_diameter - m.pilot_allowance, h=m.pilot_depth + EPSILON)
            )
        )
    for cutout in c.cutouts:
        cutter = _build_cutout(cutout, wall_thickness=c.wall_thickness, box_height=c.height)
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
    solid = _edged_block(config.width, config.depth, config.lid.thickness, config.edges.size, config.edges.style)
    if config.lid.registration:
        overlap = min(EPSILON, config.lid.thickness)
        wall = config.wall_thickness
        radius = config.lid.fastener.boss_diameter / 2
        interior = translate([wall, wall])(
            _footprint(config.width - 2 * wall, config.depth - 2 * wall, config.edges.size, config.edges.style)
        )
        for x, y in fastener_positions(config.width, config.depth, wall, 2 * radius):
            boss = translate([x, y])(circle(r=radius))
            for left, bottom, right, top in boss_support_rectangles(config.width, config.depth, wall, radius, x, y):
                boss += translate([left, bottom])(square([right - left, top - bottom]))
            interior -= boss
        clearance = config.lid.registration.clearance
        outer = offset(r=-clearance)(interior) if clearance else interior
        inner = offset(r=-config.lid.registration.thickness)(outer)
        solid += translate([0, 0, config.lid.thickness - overlap])(
            linear_extrude(config.lid.registration.depth + overlap)(outer - inner)
        )
    for x, y in fastener_positions(
        config.width, config.depth, config.wall_thickness, config.lid.fastener.boss_diameter
    ):
        solid -= translate([x, y, 0])(
            _build_lid_clearance_hole(
                config.lid.fastener.screw_diameter + config.lid.fastener.clearance_allowance, config.lid.thickness
            )
        )
    return solid
