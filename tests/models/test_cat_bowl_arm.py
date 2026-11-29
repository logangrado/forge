from solid2 import OpenSCADObjectPlus

from forge.models.cat_bowl_arm.cat_bowl_arm import SCAD_INCLUDES, build


def test_build_returns_geometry():
    result = build()
    assert isinstance(result, OpenSCADObjectPlus)


def test_bosl2_includes_resolve_to_repo_submodule():
    """Regression: BOSL2 paths must point at the lib/BOSL2 submodule at the
    project root, not src/lib/BOSL2."""
    for include in SCAD_INCLUDES:
        assert include.is_file(), f"BOSL2 include not found: {include}"
