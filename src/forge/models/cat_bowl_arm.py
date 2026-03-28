import solid2
from pydantic import BaseModel
from solid2 import OpenSCADObjectPlus, cube, cylinder

from forge.render import render


class Params(BaseModel):
    # All dimensions in mm
    base_diameter: float = 10
    base_height: float = 2
    hole_diameter: float = 1

    arm_length: float = 40
    arm_offset: float = 2
    arm_width: float = 2


def build(params: Params = Params()) -> OpenSCADObjectPlus:
    """Cat bowl arm replacement part.

    A circular base with a rectangular arm extending outward.
    """
    model = solid2.union()

    # Circular base
    model += cylinder(r=params.base_diameter / 2, h=params.base_height)

    # Arm body
    arm_y = -params.arm_width / 2 + params.arm_offset
    model += cube([params.arm_length, params.arm_width, params.base_height]).translate(0, arm_y, 0)

    # Rounded tip — cylinder centered on the arm's far end
    model += cylinder(r=params.arm_width / 2, h=params.base_height).translate(params.arm_length, params.arm_offset, 0)

    # Hole through base center (epsilon on z avoids surface z-fighting in OpenSCAD)
    eps = 0.1
    model -= cylinder(r=params.hole_diameter / 2, h=params.base_height + eps).down(eps / 2)

    return model


if __name__ == "__main__":
    render(build(), name="cat_bowl_arm")
