from math import cos, radians, sin

import pytest
from solid2 import cube, intersection, rotate, translate

from forge.enclosure import build_box, build_lid

from .conftest import config
from .test_geometry import mesh_volume, render_stl, stl_vertices

REGISTRATION = dict(depth=2, thickness=1.2, clearance=0.25)


@pytest.mark.parametrize("style", ["ROUNDED", "CHAMFERED"])
@pytest.mark.parametrize("wall,clearance", [(2, 0), (2, 0.25), (6, 0.25)])
def test_registered_lid_prints_upwards_and_fits_box(tmp_path, style, wall, clearance):
    c = config(registration=REGISTRATION | {"clearance": clearance}, wall_thickness=wall, edge_style=style, edge_size=1)
    lid = build_lid(c)
    result, output = render_stl(tmp_path, lid, fn=32)
    assert result.returncode == 0, result.stderr
    vertices = stl_vertices(output)
    assert [(min(a), max(a)) for a in zip(*vertices, strict=True)] == [(0, 100), (0, 80), (0, 4)]
    assembled = translate([0, c.depth, c.height + c.lid.thickness])(rotate([180, 0, 0])(lid))
    result, output = render_stl(tmp_path, intersection()(build_box(c), assembled), fn=32)
    if result.returncode == 0:
        assert mesh_volume(stl_vertices(output)) < 0.001
    else:
        assert "empty" in result.stderr.lower()


@pytest.mark.parametrize("wall,clearance", [(2, 0), (2, 0.25), (6, 0.25)])
def test_registration_cross_section_is_one_hollow_loop(tmp_path, wall, clearance):
    c = config(wall_thickness=wall, registration=REGISTRATION | {"clearance": clearance})
    section = intersection()(build_lid(c), translate([0, 0, 2.5])(cube([c.width, c.depth, 0.5])))
    result, output = render_stl(tmp_path, section, fn=32)
    assert result.returncode == 0, result.stderr
    vertices = stl_vertices(output)
    faces = [tuple(vertices[i : i + 3]) for i in range(0, len(vertices), 3)]
    edges = {tuple(sorted((face[i], face[(i + 1) % 3]))) for face in faces for i in range(3)}
    # A closed triangulated torus has Euler characteristic zero.
    assert len(set(vertices)) - len(edges) + len(faces) == 0
    neighbors = {}
    for a, b in edges:
        neighbors.setdefault(a, set()).add(b)
        neighbors.setdefault(b, set()).add(a)
    seen, pending = set(), [vertices[0]]
    while pending:
        vertex = pending.pop()
        if vertex not in seen:
            seen.add(vertex)
            pending.extend(neighbors[vertex] - seen)
    assert seen == set(vertices)


def test_registration_rejects_depth_at_floor():
    with pytest.raises(ValueError, match="registration"):
        config(registration=REGISTRATION | {"depth": 28})


def test_registration_allows_cutout_behind_lip():
    cutout = dict(wall="FRONT", x=50, y=27, width=5, height=3, alignment="LOWER_LEFT")
    config(registration=REGISTRATION, cutouts=[cutout])
    with pytest.raises(ValueError, match="cutout"):
        config(registration=REGISTRATION, cutouts=[cutout | {"height": 3.01}])


def test_registration_allows_high_cutout_near_boss():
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
        ((8.4, 2.3, 3), True),
        ((7.3, 7.3, 3), True),
        ((8.5, 8.5, 3), False),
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


@pytest.mark.parametrize(
    "clearance,distance,occupied",
    [(0.25, 4.1, False), (0.25, 4.5, True), (0.75, 4.5, False), (0.75, 5.0, True), (0.75, 6.1, False)],
)
def test_registration_clearance_tracks_curved_boss(tmp_path, clearance, distance, occupied):
    c = config(registration=REGISTRATION | {"clearance": clearance})
    coordinate = 4 + distance / 2**0.5
    probe = intersection()(build_lid(c), translate([coordinate, coordinate, 3])(cube([0.02] * 3)))
    result, _ = render_stl(tmp_path, probe, fn=64)
    assert (result.returncode == 0) == occupied, result.stderr
    if not occupied:
        assert "empty" in result.stderr.lower()


def test_registration_rejects_tall_mount_at_lip():
    mount = dict(x=50, y=4, screw_diameter=1, height=27, wall_thickness=0.5, pilot_allowance=0.2, pilot_depth=2)
    with pytest.raises(ValueError, match="registration.*mount"):
        config(registration=REGISTRATION, mounts=[mount])
    config(mounts=[mount])


def test_registration_rejects_tall_mount_at_curved_corner():
    mount = dict(x=8, y=8, screw_diameter=1, height=27, wall_thickness=0.5, pilot_allowance=0.2, pilot_depth=2)
    config(mounts=[mount])
    with pytest.raises(ValueError, match="registration.*mount"):
        config(registration=REGISTRATION, mounts=[mount])


def test_registration_rejects_when_bosses_leave_no_hollow_center():
    config(width=17, depth=17)
    with pytest.raises(ValueError, match="registration.*space"):
        config(width=17, depth=17, registration=REGISTRATION | {"thickness": 2.5})


def test_registration_rejects_thickness_without_room():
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


@pytest.mark.parametrize("style", ["ROUNDED", "CHAMFERED"])
@pytest.mark.parametrize("clearance", [0, 0.25])
def test_registration_clears_treated_interior_corners(tmp_path, style, clearance):
    c = config(
        wall_thickness=6,
        floor_thickness=3,
        lid_thickness=6,
        lid_screw_diameter=1,
        edge_size=3,
        edge_style=style,
        registration=REGISTRATION | {"clearance": clearance},
    )
    lid = translate([0, c.depth, c.height + c.lid.thickness])(rotate([180, 0, 0])(build_lid(c)))
    result, output = render_stl(tmp_path, intersection()(build_box(c), lid), fn=32)
    if result.returncode == 0:
        assert mesh_volume(stl_vertices(output)) < 0.001
    else:
        assert "empty" in result.stderr.lower()


def test_registration_accepts_clear_tall_mount(tmp_path):
    mount = dict(x=10, y=40, screw_diameter=0.1, height=27, wall_thickness=0.04, pilot_allowance=0.01, pilot_depth=2)
    c = config(width=20, depth=80, mounts=[mount], registration=REGISTRATION | {"clearance": 0.6})
    lid = translate([0, c.depth, c.height + c.lid.thickness])(rotate([180, 0, 0])(build_lid(c)))
    result, output = render_stl(tmp_path, intersection()(build_box(c), lid), fn=64)
    if result.returncode == 0:
        assert mesh_volume(stl_vertices(output)) < 0.001
    else:
        assert "empty" in result.stderr.lower()


@pytest.mark.parametrize("distance,occupied", [(4.24, False), (4.26, True), (5.44, True), (5.46, False)])
def test_registration_curved_boss_faceted_boundary(tmp_path, distance, occupied):
    c = config(registration=REGISTRATION)
    coordinate = 4 + distance / 2**0.5
    probe = intersection()(build_lid(c), translate([coordinate, coordinate, 3])(cube([0.001] * 3)))
    result, _ = render_stl(tmp_path, probe, fn=64)
    assert (result.returncode == 0) == occupied, result.stderr


def test_registration_rejects_overlapping_expanded_bosses():
    with pytest.raises(ValueError, match="registration.*space"):
        config(width=17, depth=80, registration=REGISTRATION | {"clearance": 0.6})


def test_registration_rejects_mount_in_faceted_boss_clearance():
    mount = dict(
        x=4 + 4.499 * cos(radians(5.625)),
        y=4 + 4.499 * sin(radians(5.625)),
        screw_diameter=0.1,
        height=27,
        wall_thickness=0.04,
        pilot_allowance=0.01,
        pilot_depth=2,
    )
    config(mounts=[mount])
    with pytest.raises(ValueError, match="registration.*mount"):
        config(mounts=[mount], registration=REGISTRATION | {"clearance": 0.6})


def test_registration_accepts_hollow_loop_near_expanded_boss_limit(tmp_path):
    c = config(width=17.21, depth=80, registration=REGISTRATION | {"clearance": 0.6})
    section = intersection()(build_lid(c), translate([0, 0, 2.5])(cube([c.width, c.depth, 0.5])))
    result, output = render_stl(tmp_path, section, fn=64)
    assert result.returncode == 0, result.stderr
    vertices = stl_vertices(output)
    faces = [tuple(vertices[i : i + 3]) for i in range(0, len(vertices), 3)]
    edges = {tuple(sorted((face[i], face[(i + 1) % 3]))) for face in faces for i in range(3)}
    assert len(set(vertices)) - len(edges) + len(faces) == 0
    neighbors = {}
    for a, b in edges:
        neighbors.setdefault(a, set()).add(b)
        neighbors.setdefault(b, set()).add(a)
    seen, pending = set(), [vertices[0]]
    while pending:
        vertex = pending.pop()
        if vertex not in seen:
            seen.add(vertex)
            pending.extend(neighbors[vertex] - seen)
    assert seen == set(vertices)


def test_registration_accepts_hollow_loop_near_width_limit(tmp_path):
    c = config(width=17, depth=80, registration=REGISTRATION | {"thickness": 6.24})
    section = intersection()(build_lid(c), translate([0, 0, 2.5])(cube([c.width, c.depth, 0.5])))
    result, output = render_stl(tmp_path, section, fn=64)
    assert result.returncode == 0, result.stderr
    vertices = stl_vertices(output)
    faces = [tuple(vertices[i : i + 3]) for i in range(0, len(vertices), 3)]
    edges = {tuple(sorted((face[i], face[(i + 1) % 3]))) for face in faces for i in range(3)}
    assert len(set(vertices)) - len(edges) + len(faces) == 0
