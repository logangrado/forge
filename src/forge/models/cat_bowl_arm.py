from solid2 import OpenSCADObjectPlus, cube

from forge.render import render


def build() -> OpenSCADObjectPlus:
    """Cat bowl arm replacement part.

    TODO: replace placeholder with actual geometry.
    """
    return cube([10, 10, 10])


if __name__ == "__main__":
    render(build(), name="cat_bowl_arm")
