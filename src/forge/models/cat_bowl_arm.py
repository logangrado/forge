import math
from pathlib import Path

import solid2
from pydantic import BaseModel
from solid2 import (
    OpenSCADObjectPlus,
    circle,
    cylinder,
    hull,
    import_scad,
    intersection,
    linear_extrude,
    square,
)

from forge.render import render

# BOSL2 paths relative to project root (lib/BOSL2 is a git submodule)
_bosl2_root = Path(__file__).parents[3] / "lib/BOSL2"
_bosl2_rounding = import_scad(_bosl2_root / "rounding.scad")

# std.scad must be included (not just used) so BOSL2 constants/functions are in scope
SCAD_INCLUDES = [_bosl2_root / "std.scad"]


class Params(BaseModel):
    # Base plate
    base_diameter: float = 30.5
    base_thickness: float = 4.0
    flat_edge_dist: float = 8.5  # hinge center to +y flat edge (mm)
    base_bulge_r: float = 5.0  # radius of hull circle producing retainer-pin-side bulge

    # Hinge post
    hinge_post_od: float = 3.8  # hole_d + 2 × 0.8 mm wall (2 printer passes at 0.4 mm)
    hinge_post_hole_d: float = 2.2  # 2 mm pin + 0.1 mm clearance each side
    hinge_post_h: float = 14.4

    # Retainer pin — three stacked cylinders: bottom, waist, top
    retainer_pin_dist: float = 12.95  # center-to-center from hinge post
    retainer_pin_angle: float = -145.0  # degrees from +x axis; negative = clockwise
    retainer_bottom_h: float = 5.5
    retainer_bottom_d: float = 5.6
    retainer_waist_h: float = 5.8
    retainer_waist_d: float = 3.0
    retainer_waist_min_h: float = 5.0  # minimum straight waist height (actuator arm needs ≥5 mm)
    retainer_top_d: float = 6.9
    # retainer_top_h is derived; cone starts after retainer_waist_min_h

    # Bridge (hull of two circles, extruded; sits flush with tops of both posts)
    bridge_thickness: float = 3.0
    bridge_retainer_d: float = 6.8  # bridge circle diameter at the retainer pin

    # Arm
    arm_width: float = 5.5
    arm_nub_center_x: float = 57.65  # nub center x from hinge center
    arm_l_total_h: float = 9.0  # arm top edge to bottom of L-bend
    arm_nub_dist_from_top: float = 7.0  # nub center y-distance from arm top edge
    arm_corner_r: float = 1.5  # XY corner rounding radius for inner L corners
    arm_l_outer_r: float = 2.0  # XY rounding radius for the outer L bend corner

    # Arm tip nub: narrow stem + wider cap (both vertical cylinders)
    arm_nub_stem_d: float = 3.0
    arm_nub_stem_h: float = 5.0
    arm_nub_cap_d: float = 5.0
    arm_nub_cap_h: float = 1.5

    # Underside spacing nub (modeled here; print as a separate part)
    spacing_nub_h: float = 3.0

    # Chamfer applied to arm edges via BOSL2 offset_sweep
    chamfer: float = 0.3

    @property
    def retainer_top_h(self) -> float:
        return self.hinge_post_h - self.retainer_bottom_h - self.retainer_waist_h

    @property
    def retainer_pin_xy(self) -> tuple[float, float]:
        angle_rad = math.radians(self.retainer_pin_angle)
        return (
            self.retainer_pin_dist * math.cos(angle_rad),
            self.retainer_pin_dist * math.sin(angle_rad),
        )


def _build_base_plate(params: Params) -> OpenSCADObjectPlus:
    r = params.base_diameter / 2
    # Circle clipped at the +y flat edge (where the arm joins)
    clipped = intersection()(
        circle(r=r),
        square([r * 2 + 2, params.flat_edge_dist + r]).translate(-(r + 1), -r, 0),
    )
    # Smooth outward bulge on the retainer-pin side via hull with a small circle
    rx, ry = params.retainer_pin_xy
    plate_2d = hull()(clipped, circle(r=params.base_bulge_r).translate(rx, ry, 0))
    return linear_extrude(height=params.base_thickness)(plate_2d)


def _build_hinge_post(params: Params) -> OpenSCADObjectPlus:
    z0 = params.base_thickness
    return cylinder(r=params.hinge_post_od / 2, h=params.hinge_post_h).translate(0, 0, z0)


def _hinge_hole(params: Params) -> OpenSCADObjectPlus:
    """Through-hole for the hinge pin. Subtracted from the full union in build()
    so it cuts through both the base plate and the hinge post."""
    z_start = -(params.spacing_nub_h + 0.5)
    hole_h = params.spacing_nub_h + params.base_thickness + params.hinge_post_h + 1
    return cylinder(r=params.hinge_post_hole_d / 2, h=hole_h).translate(0, 0, z_start)


def _build_retainer_pin(params: Params) -> OpenSCADObjectPlus:
    rx, ry = params.retainer_pin_xy
    z0 = params.base_thickness
    waist_r = params.retainer_waist_d / 2
    top_r = params.retainer_top_d / 2
    cone_h = top_r - waist_r  # 45° taper: height = radius difference

    # Cone starts after the minimum straight waist, cutting into both waist and top sections
    cone_z = params.retainer_bottom_h + params.retainer_waist_min_h
    top_z = cone_z + cone_h
    top_h = params.hinge_post_h - top_z  # remaining height above the cone

    bottom = cylinder(r=params.retainer_bottom_d / 2, h=params.retainer_bottom_h)
    waist = cylinder(r=waist_r, h=params.retainer_waist_min_h).translate(0, 0, params.retainer_bottom_h)
    cone = cylinder(r1=waist_r, r2=top_r, h=cone_h).translate(0, 0, cone_z)
    top = cylinder(r=top_r, h=top_h).translate(0, 0, top_z)
    return (bottom + waist + cone + top).translate(rx, ry, z0)


def _build_bridge(params: Params) -> OpenSCADObjectPlus:
    rx, ry = params.retainer_pin_xy
    cone_h = params.retainer_top_d / 2 - params.retainer_waist_d / 2
    post_top = params.base_thickness + params.hinge_post_h

    # Hinge post side: bridge bottom sits at the cone top (cone fully visible)
    hinge_z = params.base_thickness + params.retainer_bottom_h + params.retainer_waist_min_h + cone_h

    # Retainer pin side: bridge bottom sits at the cone bottom (sloped underside)
    retainer_z = params.base_thickness + params.retainer_bottom_h + params.retainer_waist_min_h

    # Hull of two cylinders at different heights → diagonal underside
    return hull()(
        cylinder(r=params.hinge_post_od / 2, h=post_top - hinge_z).translate(0, 0, hinge_z),
        cylinder(r=params.bridge_retainer_d / 2, h=post_top - retainer_z).translate(rx, ry, retainer_z),
    )


def _build_arm(params: Params) -> OpenSCADObjectPlus:
    top_y = params.flat_edge_dist
    bottom_y = params.flat_edge_dist - params.arm_width
    l_bottom_y = params.flat_edge_dist - params.arm_l_total_h
    nub_x = params.arm_nub_center_x
    half_w = params.arm_width / 2

    # L-shaped 6-point path: arm body + perpendicular tip extending in -y
    path = [
        [0, top_y],
        [nub_x + half_w, top_y],
        [nub_x + half_w, l_bottom_y],
        [nub_x - half_w, l_bottom_y],
        [nub_x - half_w, bottom_y],
        [0, bottom_y],
    ]
    # Per-corner radii: corners 1 and 2 form the outer arc of the L bend
    corner_radii = [params.arm_corner_r] * len(path)
    corner_radii[1] = params.arm_l_outer_r
    corner_radii[2] = params.arm_l_outer_r

    arm = _bosl2_rounding.offset_sweep(
        path=_bosl2_rounding.round_corners(path, r=corner_radii),
        height=params.base_thickness,
        top=_bosl2_rounding.os_chamfer(height=params.chamfer),
        bottom=_bosl2_rounding.os_chamfer(height=params.chamfer),
    )

    # Nub: stem → 45° cone → cap, sitting on top of the arm surface (z=base_thickness)
    nub_y = params.flat_edge_dist - params.arm_nub_dist_from_top
    nub_z = params.base_thickness
    stem_r = params.arm_nub_stem_d / 2
    cap_r = params.arm_nub_cap_d / 2
    cone_h = cap_r - stem_r  # 45° angle: height equals radius difference
    stem = cylinder(r=stem_r, h=params.arm_nub_stem_h).translate(nub_x, nub_y, nub_z)
    cone = cylinder(r1=stem_r, r2=cap_r, h=cone_h).translate(nub_x, nub_y, nub_z + params.arm_nub_stem_h)
    cap = cylinder(r=cap_r, h=params.arm_nub_cap_h).translate(nub_x, nub_y, nub_z + params.arm_nub_stem_h + cone_h)
    return arm + stem + cone + cap


def _build_spacing_nub(params: Params) -> OpenSCADObjectPlus:
    # Sits below the base plate on the hinge post axis.
    # NOTE: print this as a separate part — the overhang makes it unprintable in place.
    return cylinder(r=params.hinge_post_od / 2, h=params.spacing_nub_h).translate(0, 0, -params.spacing_nub_h)


def build(params: Params = Params()) -> OpenSCADObjectPlus:
    """Cat bowl arm replacement part.

    Clipped-circle base plate with smooth retainer-pin-side bulge, hinge post
    (through-hole for mounting pin), 3-cylinder retainer pin, bridge, and arm
    with mushroom tip nub.  The underside spacing nub is included in the model
    but should be printed as a separate part.
    """
    model = solid2.union()
    model += _build_base_plate(params)
    model += _build_hinge_post(params)
    model += _build_retainer_pin(params)
    model += _build_bridge(params)
    model += _build_arm(params)
    model += _build_spacing_nub(params)
    model -= _hinge_hole(params)
    return model


if __name__ == "__main__":
    render(build(), name="cat_bowl_arm", includes=SCAD_INCLUDES)
