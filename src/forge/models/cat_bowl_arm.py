from pydantic import BaseModel, model_validator
from solid2 import OpenSCADObjectPlus, cube, cylinder, translate

from forge.render import render


class Params(BaseModel):
    # All dimensions in mm
    base_diameter: float = 10
    base_height: float = 2

    arm_length: float = 40
    arm_width: float = 2
    arm_height: float | None = None  # defaults to base_height if not set

    @model_validator(mode="after")
    def _apply_defaults(self) -> "Params":
        if self.arm_height is None:
            self.arm_height = self.base_height
        return self


def build(params: Params = Params()) -> OpenSCADObjectPlus:
    """Cat bowl arm replacement part.

    A circular base with a rectangular arm extending outward.
    """
    base = cylinder(r=params.base_diameter / 2, h=params.base_height)

    # Arm centered on y=0, starting at the edge of the base circle
    arm_start = params.base_diameter / 2
    arm = translate([arm_start, -params.arm_width / 2, 0])(
        cube([params.arm_length, params.arm_width, params.arm_height])
    )

    return base + arm


if __name__ == "__main__":
    render(build(), name="cat_bowl_arm")
