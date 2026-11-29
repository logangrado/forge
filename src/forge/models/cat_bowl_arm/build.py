"""Printable cat bowl arm and separate underside spacing nub."""

import math

import numpy as np
from build123d import Face, Location, Part, Pos, Shell, Solid, Wire
from scipy.spatial import ConvexHull

from forge.model import AssemblyInstance, Model, PrintablePart
from forge.models.cat_bowl_arm.config import Params as Config


def _circle(x, y, r, z=0):
    # Match the legacy reference exports' OpenSCAD $fn=64 facets.
    return [(x + r * math.cos(2 * math.pi * i / 64), y + r * math.sin(2 * math.pi * i / 64), z) for i in range(64)]


def _face(points):
    return Face(Wire.make_polygon(points))


def _hull_2d(points):
    points = np.array(points)
    hull = ConvexHull(points[:, :2])
    return _face(points[hull.vertices].tolist())


def _hull_3d(points):
    points = np.array(points)
    hull = ConvexHull(points)
    groups = {}
    for triangle, equation in zip(hull.simplices, hull.equations):
        key = tuple(np.round(equation, 7))
        groups.setdefault(key, set()).update(triangle)
    faces = []
    for equation, indices in groups.items():
        normal = np.array(equation[:3])
        pts = points[list(indices)]
        center = pts.mean(axis=0)
        axis = pts[0] - center
        axis /= np.linalg.norm(axis)
        other = np.cross(normal, axis)
        order = np.argsort(np.arctan2((pts - center) @ other, (pts - center) @ axis))
        faces.append(_face(pts[order].tolist()))
    return Solid(Shell(faces))


def _cylinder(r, h, x=0, y=0, z=0):
    return Solid.extrude(_face(_circle(x, y, r, z)), (0, 0, h))


def _cone(r1, r2, h, x, y, z):
    return Solid.make_loft(
        [Wire.make_polygon(_circle(x, y, r1, z)), Wire.make_polygon(_circle(x, y, r2, z + h))], ruled=True
    )


def _arm_and_tip(p):
    x, top, w = p.arm_nub_center_x, p.flat_edge_dist, p.arm_width
    points = [
        (0, top, 0),
        (x + w / 2, top, 0),
        (x + w / 2, top - p.arm_l_total_h, 0),
        (x - w / 2, top - p.arm_l_total_h, 0),
        (x - w / 2, top - w, 0),
        (0, top - w, 0),
    ]
    face = _face(points)
    for i in (0, 1, 2, 3, 4, 5):
        vertex = min(face.vertices(), key=lambda v: (v.X - points[i][0]) ** 2 + (v.Y - points[i][1]) ** 2)
        radius = p.arm_l_outer_r if i in (1, 2) else p.arm_corner_r
        if radius:
            face = face.fillet_2d(radius, [vertex])
    arm = Solid.extrude(face, (0, 0, p.base_thickness))
    edges = [e for e in arm.edges() if abs(e.bounding_box().max.Z - e.bounding_box().min.Z) < 1e-7]
    if p.chamfer:
        arm = arm.chamfer(p.chamfer, None, edges)
    y, z = top - p.arm_nub_dist_from_top, p.base_thickness
    stem, cap = p.arm_nub_stem_d / 2, p.arm_nub_cap_d / 2
    return arm.fuse(
        _cylinder(stem, p.arm_nub_stem_h, x, y, z),
        _cone(stem, cap, cap - stem, x, y, z + p.arm_nub_stem_h),
        _cylinder(cap, p.arm_nub_cap_h, x, y, z + p.arm_nub_stem_h + cap - stem),
    )


def _base_plate(p):
    rx, ry = p.retainer_pin_xy
    r = p.base_diameter / 2
    circle = _circle(0, 0, r)
    clipped = []
    for a, b in zip(circle, circle[1:] + circle[:1]):
        if a[1] <= p.flat_edge_dist:
            clipped.append(a)
        if (a[1] < p.flat_edge_dist < b[1]) or (b[1] < p.flat_edge_dist < a[1]):
            t = (p.flat_edge_dist - a[1]) / (b[1] - a[1])
            clipped.append((a[0] + t * (b[0] - a[0]), p.flat_edge_dist, 0))
    return Solid.extrude(_hull_2d(clipped + _circle(rx, ry, p.base_bulge_r)), (0, 0, p.base_thickness))


def _build_printable_arm(p):
    rx, ry = p.retainer_pin_xy
    z = p.base_thickness
    cone_h = (p.retainer_top_d - p.retainer_waist_d) / 2
    cone_z = z + p.retainer_bottom_h + p.retainer_waist_min_h
    post_top = z + p.hinge_post_h
    bridge = _hull_3d(
        _circle(0, 0, p.hinge_post_od / 2, cone_z + cone_h)
        + _circle(0, 0, p.hinge_post_od / 2, post_top)
        + _circle(rx, ry, p.bridge_retainer_d / 2, cone_z)
        + _circle(rx, ry, p.bridge_retainer_d / 2, post_top)
    )
    shape = _base_plate(p).fuse(
        _cylinder(p.hinge_post_od / 2, p.hinge_post_h, z=z),
        _cylinder(p.retainer_bottom_d / 2, p.retainer_bottom_h, rx, ry, z),
        _cylinder(p.retainer_waist_d / 2, p.retainer_waist_min_h, rx, ry, z + p.retainer_bottom_h),
        _cone(p.retainer_waist_d / 2, p.retainer_top_d / 2, cone_h, rx, ry, cone_z),
        _cylinder(p.retainer_top_d / 2, post_top - cone_z - cone_h, rx, ry, cone_z + cone_h),
        bridge,
        _arm_and_tip(p),
    )
    return shape.cut(_cylinder(p.hinge_post_hole_d / 2, post_top + 1, z=-0.5))


def _build_spacing_nub(p):
    return _cylinder(p.hinge_post_od / 2, p.spacing_nub_h).cut(
        _cylinder(p.hinge_post_hole_d / 2, p.spacing_nub_h + 1, z=-0.5)
    )


def build(config: Config = Config()) -> Model:
    if config.arm_corner_r <= 0:
        raise ValueError("arm_corner_r must be positive; zero produces invalid legacy geometry")
    return Model(
        (
            PrintablePart("arm", Part([_build_printable_arm(config)]), (AssemblyInstance("arm", Location()),)),
            PrintablePart(
                "spacing_nub",
                Part([_build_spacing_nub(config)]),
                (AssemblyInstance("spacing_nub", Pos(0, 0, -config.spacing_nub_h)),),
            ),
        )
    )
