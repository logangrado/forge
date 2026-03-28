from pathlib import Path

import solid2
from pydantic import BaseModel
from solid2 import OpenSCADObjectPlus, cube, cylinder, import_scad

from forge.render import render

# BOSL2 paths relative to project root (lib/BOSL2 is a git submodule)
_bosl2_root = Path(__file__).parents[3] / "lib/BOSL2"
_bosl2 = import_scad(_bosl2_root / "shapes3d.scad")

# std.scad must be included (not just used) so BOSL2 constants/functions are in scope
SCAD_INCLUDES = [_bosl2_root / "std.scad"]


class Params(BaseModel):
    # All dimensions in mm
    base_diameter: float = 10
    base_height: float = 2
    hole_diameter: float = 1

    arm_length: float = 40
    arm_offset: float = 2
    arm_width: float = 2

    arm_nub_r: float = 0.75
    arm_nub_h: float = 4
    arm_nub_tip_r: float = 1
    arm_nub_tip_h: float = 1
    nub_y_offset: float = 2  # how far the nub stub extends in -Y from the arm tip

    chamfer: float = 0.3


def _build_arm(params):
    # Arm body — cuboid is centered, so translate by half-extents to match cube positioning
    arm = _bosl2.cuboid([params.arm_length, params.arm_width, params.base_height], chamfer=params.chamfer).translate(
        params.arm_length / 2, params.arm_offset, params.base_height / 2
    )

    # Rounded tip — cylinder caps the arm's far end
    arm += cylinder(r=params.arm_width / 2, h=params.base_height).translate(params.arm_length, params.arm_offset, 0)

    # Perpendicular stub extending -Y from the tip, nub sits on top of this
    nub_y = params.arm_offset - params.nub_y_offset
    arm += cube([params.arm_width, params.nub_y_offset, params.base_height]).translate(
        params.arm_length - params.arm_width / 2,
        nub_y,
        0,
    )

    # Nub at the end of the stub
    arm += cylinder(r=params.arm_nub_r, h=params.arm_nub_h).translate(params.arm_length, nub_y, 0)

    arm += cylinder(r=params.arm_nub_tip_r, h=params.arm_nub_tip_h).translate(
        params.arm_length,
        nub_y,
        params.arm_nub_h,
    )

    return arm


def _build_base(params):
    # Circular base
    model = cylinder(r=params.base_diameter / 2, h=params.base_height)

    # Hole through base center (epsilon on z avoids surface z-fighting in OpenSCAD)
    eps = 0.1
    model -= cylinder(r=params.hole_diameter / 2, h=params.base_height + eps).down(eps / 2)
    return model


def build(params: Params = Params()) -> OpenSCADObjectPlus:
    """Cat bowl arm replacement part.

    A circular base with a rectangular arm extending outward.
    """
    model = solid2.union()

    model += _build_base(params)

    model += _build_arm(params)

    return model


if __name__ == "__main__":
    render(build(), name="cat_bowl_arm", includes=SCAD_INCLUDES)
