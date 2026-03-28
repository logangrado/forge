import solid2
from pydantic import BaseModel
from solid2 import OpenSCADObjectPlus, cylinder, linear_extrude, offset, polygon

from forge.render import render


class Params(BaseModel):
    # All dimensions in mm
    base_diameter: float = 10
    base_height: float = 2
    hole_diameter: float = 1

    arm_length: float = 40
    arm_offset: float = 2  # y-position of the arm's top edge relative to base center
    arm_width: float = 2

    arm_nub_r: float = 0.75
    arm_nub_h: float = 4
    arm_nub_tip_r: float = 1
    arm_nub_tip_h: float = 1
    nub_y_offset: float = 2  # how far the nub stub extends in -Y from the arm body

    chamfer: float = 0.3


def _arm_path(params: Params) -> list[list[float]]:
    """2D footprint of the arm + nub stub in local coords.

    Origin at top-left of arm body; +x is along the arm, -y is toward the nub.

         0,0 ──────────────── L,0
          |                    |
         0,-w    L-w,-w ────  L,-w
                  |            |
                 L-w,-(w+d) ─ L,-(w+d)
    """
    w = params.arm_width
    L = params.arm_length
    d = params.nub_y_offset
    return [
        [0, 0],
        [L, 0],
        [L, -(w + d)],
        [L - w, -(w + d)],
        [L - w, -w],
        [0, -w],
    ]


def _build_arm(params: Params) -> OpenSCADObjectPlus:
    path = _arm_path(params)

    # Round all convex corners, then extrude in Z
    profile = offset(r=params.chamfer)(polygon(path))
    arm = linear_extrude(height=params.base_height)(profile)

    # Position: x starts at base edge, top edge of arm at y=arm_offset
    arm = arm.translate(params.base_diameter / 2, params.arm_offset, 0)

    # Nub sits at the center of the stub's outer face
    nub_x = params.base_diameter / 2 + params.arm_length - params.arm_width / 2
    nub_y = params.arm_offset - params.arm_width - params.nub_y_offset
    arm += cylinder(r=params.arm_nub_r, h=params.arm_nub_h).translate(nub_x, nub_y, 0)
    arm += cylinder(r=params.arm_nub_tip_r, h=params.arm_nub_tip_h).translate(nub_x, nub_y, params.arm_nub_h)

    return arm


def _build_base(params: Params) -> OpenSCADObjectPlus:
    base = cylinder(r=params.base_diameter / 2, h=params.base_height)

    # Epsilon on z avoids surface z-fighting in OpenSCAD
    eps = 0.1
    base -= cylinder(r=params.hole_diameter / 2, h=params.base_height + eps).down(eps / 2)

    return base


def build(params: Params = Params()) -> OpenSCADObjectPlus:
    """Cat bowl arm replacement part.

    A circular base with an L-shaped arm extruded from a 2D footprint.
    """
    model = solid2.union()
    model += _build_base(params)
    model += _build_arm(params)
    return model


if __name__ == "__main__":
    render(build(), name="cat_bowl_arm")
