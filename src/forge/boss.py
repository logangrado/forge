from build123d import Align, Box, Cylinder, GeomType, Part, Plane


def wall_connected_boss(cylinder: Cylinder, wall: Plane) -> tuple[Part, Box | None]:
    """Connect a cylinder parallel to a vertical wall with a full-width straight web.

    The wall normal points into the interior. The second result is the web,
    returned separately so it can also receive printable support.
    """
    if not isinstance(cylinder, Cylinder):
        raise ValueError("Boss must be a cylinder")
    normal = wall.z_dir
    if abs(normal.Z) > 1e-7:
        raise ValueError("Boss requires a vertical wall")
    caps = [face for face in cylinder.faces() if face.geom_type == GeomType.PLANE]
    start, end = (face.center() for face in caps)
    axis = (end - start).normalized()
    if abs(axis.dot(normal)) > 1e-7:
        raise ValueError("Cylinder axis must be parallel to the wall")
    distance = (start - wall.origin).dot(normal)
    if abs(distance) < 1e-7:
        return cylinder, None
    direction = -normal if distance > 0 else normal
    web = Plane(origin=start, x_dir=direction, z_dir=axis) * Box(
        abs(distance), 2 * cylinder.radius, (end - start).length, align=(Align.MIN, Align.CENTER, Align.MIN)
    )
    return cylinder.fuse(web), web
