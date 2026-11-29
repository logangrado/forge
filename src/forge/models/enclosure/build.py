"""Parameterized enclosure in printable and assembled orientations."""

from math import cos, pi, sin

from build123d import Align, Box, Location, Part, Polygon, Pos, Rot, extrude, offset

from forge.enclosure.layout import boss_support_rectangles, cutout_bounds, fastener_positions, resolved_mounts
from forge.model import AssemblyInstance, Model, PrintablePart
from forge.models.enclosure.config import Config

EPSILON = 0.01


def _polygon(points):
    return Polygon(*points, align=None)


def _circle(radius):
    # Match the legacy renderer's OpenSCAD $fn=64 surfaces.
    return _polygon([(radius * cos(2 * pi * i / 64), radius * sin(2 * pi * i / 64)) for i in range(64)])


def _footprint(width, depth, size, style):
    if not size:
        return _polygon([(0, 0), (width, 0), (width, depth), (0, depth)])
    if style == "CHAMFERED":
        return _polygon(
            [
                (size, 0),
                (width - size, 0),
                (width, size),
                (width, depth - size),
                (width - size, depth),
                (size, depth),
                (0, depth - size),
                (0, size),
            ]
        )
    points = []
    for x, y, start in [
        (width - size, size, -90),
        (width - size, depth - size, 0),
        (size, depth - size, 90),
        (size, size, 180),
    ]:
        points.extend(
            (x + size * cos((start + i * 90 / 16) * pi / 180), y + size * sin((start + i * 90 / 16) * pi / 180))
            for i in range(17)
        )
    return _polygon(points)


def _profile(width, height, size, style):
    if style == "CHAMFERED":
        return _polygon([(size, 0), (width - size, 0), (width, size), (width, height), (0, height), (0, size)])
    points = [
        (size + size * cos((180 + i * 90 / 16) * pi / 180), size + size * sin((180 + i * 90 / 16) * pi / 180))
        for i in range(17)
    ]
    points += [
        (width - size + size * cos((270 + i * 90 / 16) * pi / 180), size + size * sin((270 + i * 90 / 16) * pi / 180))
        for i in range(17)
    ]
    points += [(width, height), (0, height)]
    return _polygon(points)


def _edged_block(width, depth, height, size, style):
    if not size:
        return Box(width, depth, height, align=(Align.MIN, Align.MIN, Align.MIN))
    footprint = extrude(_footprint(width, depth, size, style), amount=height)
    xz = Pos(0, depth, 0) * Rot(90, 0, 0) * extrude(_profile(width, height, size, style), amount=depth)
    yz = Rot(0, 0, 90) * Rot(90, 0, 0) * extrude(_profile(depth, height, size, style), amount=width)
    return footprint & xz & yz


def _box(x, y, z, width, depth, height):
    return Pos(x, y, z) * Box(width, depth, height, align=(Align.MIN, Align.MIN, Align.MIN))


def _cylinder(x, y, z, radius, height):
    return Pos(x, y, z) * extrude(_circle(radius), amount=height)


def _build_box(c):
    w, d, h, wall, floor = c.width, c.depth, c.height, c.wall_thickness, c.floor.thickness
    edge = c.edges
    blank = _edged_block(w, d, h, edge.size, edge.style)
    solid = blank - Pos(wall, wall, floor) * _edged_block(w - 2 * wall, d - 2 * wall, h, edge.size, edge.style)
    holes = []
    f = c.lid.fastener
    for x, y in fastener_positions(w, d, wall, f.boss_diameter):
        solid += _cylinder(x, y, floor, f.boss_diameter / 2, h - floor)
        for left, bottom, right, top in boss_support_rectangles(w, d, wall, f.boss_diameter / 2, x, y):
            if right > left and top > bottom:
                solid += _box(left, bottom, floor, right - left, top - bottom, h - floor)
        holes.append(
            _cylinder(x, y, h - f.pilot_depth, (f.screw_diameter - f.pilot_allowance) / 2, f.pilot_depth + EPSILON)
        )
    solid &= blank
    for x, y, m in resolved_mounts(c):
        solid += _cylinder(x, y, floor, m.screw_diameter / 2 + m.wall_thickness, m.height)
        holes.append(
            _cylinder(
                x,
                y,
                floor + m.height - m.pilot_depth,
                (m.screw_diameter - m.pilot_allowance) / 2,
                m.pilot_depth + EPSILON,
            )
        )
    for cutout in c.cutouts:
        a, z, b, top = cutout_bounds(cutout)
        cutter = _box(a, -EPSILON, z, b - a, wall + 2 * EPSILON, top - z + (EPSILON if top == h else 0))
        if cutout.wall == "BACK":
            cutter = Pos(w, d, 0) * Rot(0, 0, 180) * cutter
        elif cutout.wall == "LEFT":
            cutter = Pos(0, d, 0) * Rot(0, 0, -90) * cutter
        elif cutout.wall == "RIGHT":
            cutter = Pos(w, 0, 0) * Rot(0, 0, 90) * cutter
        holes.append(cutter)
    for hole in holes:
        solid -= hole
    return Part(solid.wrapped)


def _build_lid(c):
    w, d, wall, f = c.width, c.depth, c.wall_thickness, c.lid.fastener
    solid = _edged_block(w, d, c.lid.thickness, c.edges.size, c.edges.style)
    if c.lid.registration:
        interior = Pos(wall, wall) * _footprint(w - 2 * wall, d - 2 * wall, c.edges.size, c.edges.style)
        bosses = []
        for x, y in fastener_positions(w, d, wall, f.boss_diameter):
            boss = Pos(x, y) * _circle(f.boss_diameter / 2)
            for left, bottom, right, top in boss_support_rectangles(w, d, wall, f.boss_diameter / 2, x, y):
                if right > left and top > bottom:
                    boss += Pos(left, bottom) * _footprint(right - left, top - bottom, 0, c.edges.style)
            bosses.append(boss)
        reg = c.lid.registration
        # Erode the footprint and expand the excluded bosses separately: OCC cannot
        # offset the combined outline when a narrow registration channel splits.
        outer = offset(interior, amount=-reg.clearance) if reg.clearance else interior
        inner = offset(interior, amount=-(reg.clearance + reg.thickness))
        for boss in bosses:
            outer -= offset(boss, amount=reg.clearance) if reg.clearance else boss
            inner -= offset(boss, amount=reg.clearance + reg.thickness)
        overlap = min(EPSILON, c.lid.thickness)
        solid += Pos(0, 0, c.lid.thickness - overlap) * extrude(outer - inner, amount=reg.depth + overlap)
    for x, y in fastener_positions(w, d, wall, f.boss_diameter):
        solid -= _cylinder(
            x, y, -EPSILON, (f.screw_diameter + f.clearance_allowance) / 2, c.lid.thickness + 2 * EPSILON
        )
    return Part(solid.wrapped)


def build(config: Config = Config()) -> Model:
    c = Config.model_validate(config.model_dump())
    return Model(
        (
            PrintablePart("box", _build_box(c), (AssemblyInstance("box", Location()),)),
            PrintablePart(
                "lid",
                _build_lid(c),
                (AssemblyInstance("lid", Pos(0, c.depth, c.height + c.lid.thickness) * Rot(180, 0, 0)),),
            ),
        )
    )
