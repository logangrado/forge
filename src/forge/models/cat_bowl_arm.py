from pydantic import BaseModel
from solid2 import OpenSCADObjectPlus, cube, cylinder, translate

from forge.render import render


class Params(BaseModel):
    # All dimensions in mm
    base_diameter: float = 10
    base_height: float = 2

    arm_length: float = 40
    arm_width: float = 2
    arm_offset: float = 2  # gap between base edge and arm start


def build(params: Params = Params()) -> OpenSCADObjectPlus:
    """Cat bowl arm replacement part.

    A circular base with a rectangular arm extending outward.
    Cylinder is centered at XY origin; cube is translated to match.
    """
    # Circular base — centered at XY origin by default
    base = cylinder(r=params.base_diameter / 2, h=params.base_height)

    # Arm: centered on Y, sitting on Z=0, starting at the base edge + offset
    arm_x = params.base_diameter / 2 + params.arm_offset
    arm = translate([arm_x, -params.arm_width / 2, 0])(cube([params.arm_length, params.arm_width, params.base_height]))

    return base + arm


if __name__ == "__main__":
    render(build(), name="cat_bowl_arm")
