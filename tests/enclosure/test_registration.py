import pytest
from solid2 import cube, intersection, rotate, translate

from forge.enclosure import build_box, build_lid

from .conftest import config
from .test_geometry import render_stl, stl_vertices

REGISTRATION = dict(depth=2, thickness=1.2, clearance=0.25)


@pytest.mark.parametrize("style", ["ROUNDED", "CHAMFERED"])
def test_registered_lid_prints_upwards_and_fits_box(tmp_path, style):
    c = config(registration=REGISTRATION, edge_style=style, edge_size=1)
    lid = build_lid(c)
    result, output = render_stl(tmp_path, lid, fn=32)
    assert result.returncode == 0, result.stderr
    vertices = stl_vertices(output)
    assert [(min(a), max(a)) for a in zip(*vertices, strict=True)] == [(0, 100), (0, 80), (0, 4)]
    assembled = translate([0, c.depth, c.height + c.lid.thickness])(rotate([180, 0, 0])(lid))
    result, output = render_stl(tmp_path, intersection()(build_box(c), assembled), fn=32)
    if result.returncode == 0:
        assert {v[2] for v in stl_vertices(output)} == {c.height}
    else:
        assert "empty" in result.stderr.lower()


def test_registration_rejects_depth_at_floor():
    with pytest.raises(ValueError, match="registration"):
        config(registration=REGISTRATION | {"depth": 28})


def test_registration_allows_cutout_behind_lip():
    cutout = dict(wall="FRONT", x=50, y=27, width=5, height=3, alignment="LOWER_LEFT")
    config(registration=REGISTRATION, cutouts=[cutout])
    with pytest.raises(ValueError, match="cutout"):
        config(registration=REGISTRATION, cutouts=[cutout | {"height": 3.01}])


def test_registration_allows_high_cutout_near_boss_gap():
    cutout = dict(wall="FRONT", x=8.1, y=27, width=0.1, height=2, alignment="LOWER_LEFT")
    config(registration=REGISTRATION, cutouts=[cutout])


@pytest.mark.parametrize("style", ["ROUNDED", "CHAMFERED"])
@pytest.mark.parametrize(
    "point,occupied",
    [
        ((50, 0.1, 1.9), True),
        ((50, 0.1, 0.1), False),
        ((50, 2.1, 3), False),
        ((50, 2.3, 3), True),
        ((7.9, 2.3, 3), False),
    ],
)
def test_lid_mating_face_and_registration_profile(tmp_path, style, point, occupied):
    c = config(registration=REGISTRATION, edge_style=style, edge_size=1)
    probe = intersection()(build_lid(c), translate(point)(cube([0.05, 0.05, 0.05])))
    result, output = render_stl(tmp_path, probe, fn=32)
    if occupied:
        assert result.returncode == 0 and output.exists(), result.stderr
    else:
        assert result.returncode != 0 and "empty" in result.stderr.lower()


def test_registration_rejects_tall_mount_at_lip():
    mount = dict(x=50, y=4, screw_diameter=1, height=27, wall_thickness=0.5, pilot_allowance=0.2, pilot_depth=2)
    with pytest.raises(ValueError, match="registration.*mount"):
        config(registration=REGISTRATION, mounts=[mount])
    config(mounts=[mount])


def test_registration_rejects_segments_without_room():
    with pytest.raises(ValueError, match="registration"):
        config(registration=REGISTRATION | {"thickness": 40})


def test_top_opening_is_rendered_and_bosses_remain_protected(tmp_path):
    cutout = dict(wall="FRONT", x=50, y=27, width=5, height=3, alignment="LOWER_LEFT")
    c = config(registration=REGISTRATION, cutouts=[cutout])
    probe = intersection()(build_box(c), translate([51, 0.5, 29.9])(cube([0.1] * 3)))
    result, _ = render_stl(tmp_path, probe)
    assert result.returncode != 0 and "empty" in result.stderr.lower()
    with pytest.raises(ValueError, match="boss"):
        config(registration=REGISTRATION, cutouts=[cutout | {"x": 4}])


@pytest.mark.parametrize("style", ["ROUNDED", "CHAMFERED"])
def test_registered_lid_holes_align_with_boss_pilots(tmp_path, style):
    c = config(registration=REGISTRATION, edge_style=style, edge_size=1)
    lid = translate([0, c.depth, c.height + c.lid.thickness])(rotate([180, 0, 0])(build_lid(c)))
    assembled = build_box(c) + lid
    for x, y in [(4, 4), (96, 4), (4, 76), (96, 76)]:
        probe = intersection()(assembled, translate([x - 0.05, y - 0.05, 29])(cube([0.1, 0.1, 2])))
        result, _ = render_stl(tmp_path, probe, fn=32)
        assert result.returncode != 0 and "empty" in result.stderr.lower()
