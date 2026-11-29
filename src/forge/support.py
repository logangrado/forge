import math

from build123d import Align, Box, Compound, Cylinder, GeomType, Keep, Plane, Solid, Vector


def wall_support(feature: Box | Cylinder, wall: Plane, angle: float = 45) -> Solid | Compound:
    """Sweep an unmodified box or nonvertical cylinder to a vertical wall.

    The wall plane's normal points into the interior; angle is measured down
    from horizontal. The cylinder axis must not parallel the sweep direction.
    The returned solid is separate from the feature;
    cut any pilot holes after fusing it to the feature and wall.
    """
    if not isinstance(feature, (Box, Cylinder)):
        raise ValueError("Unsupported support feature shape")
    normal = wall.z_dir
    if abs(normal.Z) > 1e-7 or not 0 < angle < 90:
        raise ValueError("Support requires a vertical wall and angle between 0 and 90 degrees")
    bounds = feature.bounding_box()
    if isinstance(feature, Cylinder):
        caps = [face for face in feature.faces() if face.geom_type == GeomType.PLANE]
        axis = caps[0].normal_at()
        if abs(axis.Z) > 1 - 1e-7:
            raise ValueError("Cylinder support requires a nonvertical cylinder")
        distance = max(
            (Vector(x, y, z) - wall.origin).dot(normal)
            for x in (bounds.min.X, bounds.max.X)
            for y in (bounds.min.Y, bounds.max.Y)
            for z in (bounds.min.Z, bounds.max.Z)
        )
    else:
        distance = max((vertex.center() - wall.origin).dot(normal) for vertex in feature.vertices())
    if distance <= 1e-7:
        raise ValueError("Feature must extend into the interior of its supporting wall")
    vector = -normal * distance + Vector(0, 0, -distance * math.tan(math.radians(angle)))
    if isinstance(feature, Box):
        faces = [face for face in feature.faces() if face.normal_at().dot(vector) > 1e-7]
    else:
        radial = vector - axis * vector.dot(axis)
        if radial.length < 1e-7:
            raise ValueError("Cylinder axis cannot parallel the support direction")
        half = feature.split(Plane(origin=(caps[0].center() + caps[1].center()) * 0.5, z_dir=radial), Keep.TOP)
        faces = [face for face in half.faces() if face.geom_type == GeomType.CYLINDER]
        faces += [face for face in caps if face.normal_at().dot(vector) > 1e-7]
    sweeps = [Solid.extrude(face, vector) for face in faces]
    support = sweeps[0]
    for sweep in sweeps[1:]:
        support = support.fuse(sweep)
    bounds = support.bounding_box()
    center = bounds.center()
    projected = center - normal * (center - wall.origin).dot(normal)
    size = 2 * (bounds.max - bounds.min).length + 2
    clip = Plane(origin=projected, z_dir=normal) * Box(size, size, size, align=(Align.CENTER, Align.CENTER, Align.MIN))
    result = support & clip
    if result is None:
        raise ValueError("Support does not intersect the interior of its supporting wall")
    return result
