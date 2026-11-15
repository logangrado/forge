from math import cos, isfinite, radians, sin


def fastener_positions(width, depth, wall, diameter):
    offset = diameter / 2
    return ((offset, offset), (width - offset, offset), (offset, depth - offset), (width - offset, depth - offset))


def boss_support_rectangles(width, depth, wall, radius, x, y):
    left, right = sorted((wall if x < width / 2 else width - wall, x))
    bottom, top = sorted((wall if y < depth / 2 else depth - wall, y))
    return ((left, bottom, right, top), (left, y - radius, right, y + radius), (x - radius, bottom, x + radius, top))


def aligned_bounds(c, height, width=None):
    width = c.width if width is None else width
    horizontal = (
        0
        if c.alignment in ("LEFT", "UPPER_LEFT", "LOWER_LEFT")
        else (1 if c.alignment in ("RIGHT", "UPPER_RIGHT", "LOWER_RIGHT") else 0.5)
    )
    vertical = (
        0
        if c.alignment in ("BOTTOM", "LOWER_LEFT", "LOWER_RIGHT")
        else (1 if c.alignment in ("TOP", "UPPER_LEFT", "UPPER_RIGHT") else 0.5)
    )
    return (
        c.x - width * horizontal,
        c.y - height * vertical,
        c.x + width * (1 - horizontal),
        c.y + height * (1 - vertical),
    )


def cutout_bounds(c):
    return aligned_bounds(c, c.height)


def component_bounds(component, origin=(0, 0)):
    component = component.model_copy(update={"x": component.x - origin[0], "y": component.y - origin[1]})
    angle = radians(component.rotation % 360)
    cosine, sine = cos(angle), sin(angle)
    corners = [
        (x * cosine - y * sine, x * sine + y * cosine) for x in (0, component.width) for y in (0, component.depth)
    ]
    min_x = min(x for x, _ in corners)
    min_y = min(y for _, y in corners)
    width = max(x for x, _ in corners) - min_x
    depth = max(y for _, y in corners) - min_y
    bounds = aligned_bounds(component, depth, width)
    if not all(isfinite(value) for value in (*bounds, min_x, min_y, width, depth)):
        raise ValueError("component bounds must be finite")
    return bounds, min_x, min_y, cosine, sine


def layout_bounds(components):
    origin = (components[0].x, components[0].y)
    bounds = [component_bounds(c, origin)[0] for c in components]
    return (min(b[0] for b in bounds), min(b[1] for b in bounds), max(b[2] for b in bounds), max(b[3] for b in bounds))


def resolved_mounts(config):
    origin_x, origin_y, _, _ = layout_bounds(config.components)
    offset = config.wall_thickness + config.padding
    origin = (config.components[0].x, config.components[0].y)
    for component in config.components:
        (x, y, _, _), min_x, min_y, cosine, sine = component_bounds(component, origin)
        for mount in component.mounts:
            yield (
                x - origin_x + offset + mount.x * cosine - mount.y * sine - min_x,
                y - origin_y + offset + mount.x * sine + mount.y * cosine - min_y,
                mount,
            )
