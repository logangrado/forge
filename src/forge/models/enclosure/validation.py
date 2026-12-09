from __future__ import annotations

from math import hypot, isfinite, sqrt
from typing import TYPE_CHECKING

from .layout import boss_support_rectangles, cutout_bounds, fastener_positions, resolved_mounts

if TYPE_CHECKING:
    from .schema import EnclosureConfig

# Placement clearance is independent of the small Boolean overlap used in geometry.
CLEARANCE = 0.01


def validate_placement(config: EnclosureConfig):
    w, d, h, wall, floor = config.width, config.depth, config.height, config.wall_thickness, config.floor.thickness
    if not isfinite(w) or not isfinite(d):
        raise ValueError("layout dimensions must be finite")
    if 2 * wall >= min(w, d) or floor >= h or config.floor.min_material_below_pilot > floor:
        raise ValueError("walls and floor must leave interior space and minimum floor material")
    if config.edges.size > min(wall, floor, config.lid.thickness / 2):
        raise ValueError("edges.size must not exceed wall or floor thickness or half lid thickness")
    if config.edges.size and 2 * config.edges.size >= min(w - 2 * wall, d - 2 * wall):
        raise ValueError("edges.size must be less than half the interior width and depth")
    pilot = config.lid.fastener.screw_diameter - config.lid.fastener.pilot_allowance
    if (
        pilot <= 0
        or config.lid.fastener.boss_diameter < config.lid.fastener.screw_diameter + 2
        or config.lid.fastener.screw_diameter + config.lid.fastener.clearance_allowance
        >= config.lid.fastener.boss_diameter
    ):
        raise ValueError("lid pilot must be positive and boss needs at least 1 mm radial material")
    if config.lid.fastener.pilot_depth > h - config.floor.min_material_below_pilot:
        raise ValueError("lid boss pilot depth is invalid")
    r = config.lid.fastener.boss_diameter / 2
    positions = fastener_positions(w, d, wall, config.lid.fastener.boss_diameter)
    support_radius = config.lid.fastener.screw_diameter / 2 + 1
    if r < support_radius or 2 * r - sqrt(2) * support_radius < config.edges.size:
        raise ValueError("lid boss pilot needs supporting material at the outside corner")
    bottom_z = h - config.lid.fastener.pilot_depth
    if config.edges.size and bottom_z < config.edges.size:
        edge = config.edges.size
        inset = edge - sqrt(edge**2 - (edge - bottom_z) ** 2) if config.edges.style == "ROUNDED" else edge - bottom_z
        if r - support_radius < inset:
            raise ValueError("lid boss pilot needs supporting material at the bottom edge")
    if (
        config.edges.size
        and config.edges.size
        >= positions[0][0] - (config.lid.fastener.screw_diameter + config.lid.fastener.clearance_allowance) / 2
    ):
        raise ValueError("edges.size must leave lid clearance holes on the flat mating face")
    features = []
    for x, y in positions:
        if x - r < 0 or y - r < 0 or x + r > w or y + r > d:
            raise ValueError("lid boss outside box")
        features.append((x, y, r, h))
    for x, y, m in resolved_mounts(config):
        radius = m.screw_diameter / 2 + m.wall_thickness
        if (
            x - radius < wall + config.edges.size + CLEARANCE
            or x + radius > w - wall - config.edges.size - CLEARANCE
            or y - radius < wall + config.edges.size + CLEARANCE
            or y + radius > d - wall - config.edges.size - CLEARANCE
        ):
            raise ValueError("mount outside interior or too close to wall")
        if floor + m.height > h or m.pilot_depth > floor + m.height - config.floor.min_material_below_pilot:
            raise ValueError("mount height or pilot depth exceeds available material")
        features.append((x, y, radius, floor + m.height))
    for i, (x, y, radius, _) in enumerate(features):
        for x2, y2, r2, _ in features[:i]:
            if hypot(x - x2, y - y2) < radius + r2 + CLEARANCE:
                raise ValueError("mounts and lid bosses must not overlap")
    for x, y, m in resolved_mounts(config):
        radius = m.screw_diameter / 2 + m.wall_thickness + CLEARANCE
        for bx, by in positions:
            for x1, y1, x2, y2 in boss_support_rectangles(w, d, wall, r, bx, by):
                if hypot(max(x1 - x, 0, x - x2), max(y1 - y, 0, y - y2)) < radius:
                    raise ValueError("mounts and lid bosses must not overlap")
    _validate_cutouts(config, features)
    if config.lid.registration:
        _validate_registration(config)
    return config


def _validate_registration(config):
    registration = config.lid.registration
    # Conservatively keep the lip above the entire interior floor transition.
    if registration.depth >= config.height - config.floor.thickness - config.edges.size:
        raise ValueError("registration depth must leave clearance above the treated floor")
    inset = registration.clearance + registration.thickness
    if min(config.width, config.depth) <= 2 * (config.lid.fastener.boss_diameter + registration.clearance):
        raise ValueError("registration requires more space between expanded bosses")
    if _registration_boundary_distance(config, config.width / 2, config.depth / 2) <= inset:
        raise ValueError("registration thickness requires more interior space")
    for x, y, mount in resolved_mounts(config):
        if config.floor.thickness + mount.height > config.height - registration.depth - CLEARANCE:
            radius = mount.screw_diameter / 2 + mount.wall_thickness + CLEARANCE
            distance = _registration_boundary_distance(config, x, y)
            if distance - radius < inset:
                raise ValueError("registration intersects mount")


def _registration_boundary_distance(config, x, y):
    w, d, wall = config.width, config.depth, config.wall_thickness
    r = config.lid.fastener.boss_diameter / 2
    distance = min(x - wall, w - wall - x, y - wall, d - wall - y)
    for bx, by in fastener_positions(w, d, wall, 2 * r):
        distance = min(distance, hypot(x - bx, y - by) - r)
        for x1, y1, x2, y2 in boss_support_rectangles(w, d, wall, r, bx, by):
            distance = min(distance, hypot(max(x1 - x, 0, x - x2), max(y1 - y, 0, y - y2)))
    return distance


def _validate_cutouts(config, features):
    w, d, h, wall, floor = config.width, config.depth, config.height, config.wall_thickness, config.floor.thickness
    rectangles = []
    for c in config.cutouts:
        a, z, b, top = cutout_bounds(c)
        length = w if c.wall in ("FRONT", "BACK") else d
        if a < wall + CLEARANCE or b > length - wall - CLEARANCE or z < floor + CLEARANCE or top > h:
            raise ValueError("cutout intersects floor, rim, or wall edge")
        if config.edges.size and (
            a < wall + config.edges.size + CLEARANCE
            or b > length - wall - config.edges.size - CLEARANCE
            or z < floor + config.edges.size + CLEARANCE
        ):
            raise ValueError("cutout intersects edge treatment")
        offset = fastener_positions(w, d, wall, config.lid.fastener.boss_diameter)[0][0]
        if (
            a < offset + config.lid.fastener.boss_diameter / 2 + CLEARANCE
            or b > length - offset - config.lid.fastener.boss_diameter / 2 - CLEARANCE
        ):
            raise ValueError("cutout intersects lid boss")
        for x, y, radius, feature_top in features:
            horizontal = x if c.wall == "FRONT" else w - x if c.wall == "BACK" else d - y if c.wall == "LEFT" else y
            distance = y if c.wall == "FRONT" else d - y if c.wall == "BACK" else x if c.wall == "LEFT" else w - x
            if (
                distance < wall + radius + CLEARANCE
                and a < horizontal + radius + CLEARANCE
                and b > horizontal - radius - CLEARANCE
                and z < feature_top + CLEARANCE
            ):
                raise ValueError("cutout intersects mount or lid boss")
        for wall_name, a2, z2, b2, top2 in rectangles:
            if (
                c.wall == wall_name
                and a < b2 + CLEARANCE
                and b > a2 - CLEARANCE
                and z < top2 + CLEARANCE
                and top > z2 - CLEARANCE
            ):
                raise ValueError("cutouts overlap")
        rectangles.append((c.wall, a, z, b, top))
