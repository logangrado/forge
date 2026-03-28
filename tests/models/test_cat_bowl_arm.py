from solid2 import OpenSCADObjectPlus

from forge.models.cat_bowl_arm import build


def test_build_returns_geometry():
    result = build()
    assert isinstance(result, OpenSCADObjectPlus)
