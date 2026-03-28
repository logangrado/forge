from solid2 import OpenSCADObjectPlus, cube, cylinder, translate

from forge.render import render

# All dimensions in mm
BASE_DIAMETER = 10
BASE_HEIGHT = 2

ARM_LENGTH = 40
ARM_WIDTH = 2
ARM_HEIGHT = 2
ARM_START = BASE_DIAMETER / 2  # flush with edge of base circle


def build() -> OpenSCADObjectPlus:
    """Cat bowl arm replacement part.

    A circular base (10mm dia, 2mm tall) with a 2x2mm arm extending 40mm outward.
    """
    base = cylinder(r=BASE_DIAMETER / 2, h=BASE_HEIGHT)

    # Arm centered on y=0, starting at the edge of the base circle
    arm = translate([ARM_START, -ARM_WIDTH / 2, 0])(cube([ARM_LENGTH, ARM_WIDTH, ARM_HEIGHT]))

    return base + arm


if __name__ == "__main__":
    render(build(), name="cat_bowl_arm")
