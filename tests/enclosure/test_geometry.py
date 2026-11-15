import math
import subprocess

import pytest
from solid2 import cube, intersection, rotate, scad_render, translate

from forge.enclosure import build_box, build_lid, load_config

from .conftest import config


def render_stl(tmp_path, geometry, *, fn=64):
    source, output = tmp_path / "part.scad", tmp_path / "part.stl"
    output.unlink(missing_ok=True)
    source.write_text(f"$fn={fn};\n" + scad_render(geometry))
    result = subprocess.run(
        ["openscad", "--export-format", "asciistl", "-o", str(output), str(source)], capture_output=True, text=True
    )
    return result, output


def stl_vertices(output):
    return [
        tuple(map(float, line.split()[1:]))
        for line in output.read_text().splitlines()
        if line.strip().startswith("vertex ")
    ]


def mesh_volume(vertices):
    volume = 0.0
    for i in range(0, len(vertices), 3):
        a, b, c = vertices[i : i + 3]
        volume += (
            a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2]) + a[2] * (b[0] * c[1] - b[1] * c[0])
        ) / 6
    return abs(volume)


class TestRenderedGeometry:
    @pytest.mark.parametrize("style", ["ROUNDED", "CHAMFERED"])
    @pytest.mark.parametrize("part", [build_box, build_lid])
    def test_edge_treatment_preserves_bounds_and_removes_exterior_corner(self, tmp_path, style, part):
        geometry = part(config(edge_style=style, edge_size=1))
        result, output = render_stl(tmp_path, geometry, fn=32)
        assert result.returncode == 0, result.stderr
        vertices = stl_vertices(output)
        height = 30 if part == build_box else 2
        assert [(min(axis), max(axis)) for axis in zip(*vertices, strict=True)] == [(0, 100), (0, 80), (0, height)]
        probe = intersection()(geometry, translate([0.05, 0.05, 1.5])(cube([0.1, 0.1, 0.1])))
        result, output = render_stl(tmp_path, probe, fn=32)
        assert result.returncode != 0 and "empty" in result.stderr.lower()

    @pytest.mark.parametrize("style,rounded", [("ROUNDED", True), ("CHAMFERED", False)])
    @pytest.mark.parametrize(
        "part,point,invert",
        [
            (build_box, (50, 0.35, 0.35), False),
            (build_box, (50, 2.35, 2.35), True),
            (build_lid, (50, 0.35, 0.35), False),
        ],
    )
    def test_rendered_edge_profiles_differ(self, tmp_path, style, rounded, part, point, invert):
        probe = intersection()(part(config(edge_style=style, edge_size=1)), translate(point)(cube([0.03] * 3)))
        result, output = render_stl(tmp_path, probe)
        occupied = not rounded if invert else rounded
        assert (result.returncode == 0 and output.exists()) == occupied
        if not occupied:
            assert "empty" in result.stderr.lower()

    @pytest.mark.parametrize("style", ["ROUNDED", "CHAMFERED"])
    def test_edged_fasteners_align_and_mate_when_assembled(self, tmp_path, style):
        c = config(edge_style=style, edge_size=1)
        box, lid = build_box(c), build_lid(c)
        assembled = box + translate([0, c.depth, c.height + c.lid.thickness])(rotate([180, 0, 0])(lid))
        for x, y in [(4, 4), (96, 4), (4, 76), (96, 76)]:
            direction = 1 if x < 50 else -1
            for geometry, offset, z, height, occupied in [
                (box, 0, 29, 0.1, False),
                (lid, 0, 1, 0.1, False),
                (box, 1.4, 29, 0.1, True),
                (lid, 1.4, 1, 0.1, False),
                (box, 1.9, 29, 0.1, True),
                (lid, 1.9, 1, 0.1, True),
                (assembled, 0, 29.95, 0.1, False),
                (assembled, 1.9, 29.95, 0.1, True),
            ]:
                probe = intersection()(
                    geometry, translate([x + direction * offset - 0.025, y - 0.025, z])(cube([0.05, 0.05, height]))
                )
                result, output = render_stl(tmp_path, probe, fn=32)
                assert (result.returncode == 0 and output.exists()) == occupied, result.stderr
                if occupied:
                    assert mesh_volume(stl_vertices(output)) == pytest.approx(0.05 * 0.05 * height, abs=0.00001)
                else:
                    assert "empty" in result.stderr.lower()

    def test_narrow_rounded_cavity_remains_open(self, tmp_path):
        c = config(
            width=10.002,
            wall_thickness=4,
            edge_size=1,
            lid_thickness=4,
            lid_boss_diameter=4.2,
            lid_screw_diameter=0.1,
            lid_pilot_allowance=0.05,
            lid_clearance_allowance=0,
        )
        probe = intersection()(build_box(c), translate([5, 40, 10])(cube([0.001, 0.1, 0.1])))
        result, _ = render_stl(tmp_path, probe)
        assert result.returncode != 0 and "empty" in result.stderr.lower()

    @pytest.mark.parametrize("point", [(2.2, 7.2, 15), (7.2, 2.2, 15), (2.2, 2.2, 15)])
    def test_boss_extends_to_both_walls_and_fills_corner_at_zero_edge_size(self, tmp_path, point):
        geometry = build_box(config(edge_size=0))
        probe = intersection()(geometry, translate(point)(cube([0.1, 0.1, 0.1])))
        result, output = render_stl(tmp_path, probe)
        assert result.returncode == 0, result.stderr
        assert mesh_volume(stl_vertices(output)) == pytest.approx(0.001, abs=0.00001)

    @pytest.mark.parametrize("style", ["ROUNDED", "CHAMFERED"])
    @pytest.mark.parametrize(
        "size,point,occupied",
        [
            (0, (50, 2.1, 2.1), False),
            (1, (50, 2.1, 2.1), True),
            (1, (50, 0.05, 0.05), False),
            (1, (50, 1, 29.8), True),
            (1, (50, 40, 1.8), True),
        ],
    )
    def test_bottom_edges_and_flat_mating_rim(self, tmp_path, style, size, point, occupied):
        part = build_lid if point == (50, 40, 1.8) else build_box
        probe = intersection()(part(config(edge_style=style, edge_size=size)), translate(point)(cube([0.05] * 3)))
        result, output = render_stl(tmp_path, probe, fn=32)
        assert (result.returncode == 0 and output.exists()) == occupied
        if not occupied:
            assert "empty" in result.stderr.lower()

    def test_moving_component_moves_rendered_standoff(self, tmp_path):
        mount = dict(x=2, y=3, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=2)
        component = dict(x=40, y=40, width=20, depth=10, alignment="CENTER", mounts=[mount])
        for component_x, x, occupied in [(40, 33, True), (40, 43, False), (50, 33, False), (50, 43, True)]:
            c = config(components=[component | {"x": component_x}])
            probe = intersection()(build_box(c), translate([x, 38, 5])(cube([0.1, 0.1, 0.1])))
            result, output = render_stl(tmp_path, probe)
            assert (result.returncode == 0 and output.exists()) == occupied
            if not occupied:
                assert "empty" in result.stderr.lower()

    @pytest.mark.parametrize(
        "alignment,dx,dy",
        [
            ("CENTER", -10, -5),
            ("TOP", -10, -10),
            ("BOTTOM", -10, 0),
            ("LEFT", 0, -5),
            ("RIGHT", -20, -5),
            ("UPPER_LEFT", 0, -10),
            ("UPPER_RIGHT", -20, -10),
            ("LOWER_LEFT", 0, 0),
            ("LOWER_RIGHT", -20, 0),
        ],
    )
    def test_component_alignment_places_rendered_mount(self, tmp_path, alignment, dx, dy):
        mount = dict(x=2, y=3, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=2)
        component = dict(x=50, y=40, width=20, depth=10, alignment=alignment, mounts=[mount])
        probe = intersection()(
            build_box(config(components=[component])), translate([53 + dx, 43 + dy, 5])(cube([0.1, 0.1, 0.1]))
        )
        result, output = render_stl(tmp_path, probe, fn=16)
        assert result.returncode == 0, result.stderr
        assert mesh_volume(stl_vertices(output)) == pytest.approx(0.001, abs=0.00001)

    @pytest.mark.parametrize("wall", ["FRONT", "BACK", "LEFT", "RIGHT"])
    @pytest.mark.parametrize(
        "alignment,dx,dz",
        [
            ("CENTER", -3, -2),
            ("TOP", -3, -4),
            ("BOTTOM", -3, 0),
            ("LEFT", 0, -2),
            ("RIGHT", -6, -2),
            ("UPPER_LEFT", 0, -4),
            ("UPPER_RIGHT", -6, -4),
            ("LOWER_LEFT", 0, 0),
            ("LOWER_RIGHT", -6, 0),
        ],
    )
    def test_cutout_opening_respects_wall_orientation_and_alignment(self, tmp_path, wall, alignment, dx, dz):
        c = config(cutouts=[dict(wall=wall, x=40, y=15, width=6, height=4, alignment=alignment)])
        left, bottom = 40 + dx, 15 + dz
        probes = [
            (left + 1, bottom + 1, False),
            (left - 0.2, bottom + 2, True),
            (left + 6.1, bottom + 2, True),
            (left + 3, bottom - 0.2, True),
            (left + 3, bottom + 4.1, True),
        ]
        for horizontal, z, occupied in probes:
            x, y = {
                "FRONT": (horizontal, 1),
                "BACK": (100 - horizontal, 79),
                "LEFT": (1, 80 - horizontal),
                "RIGHT": (99, horizontal),
            }[wall]
            probe = intersection()(build_box(c), translate([x, y, z])(cube([0.05, 0.05, 0.05])))
            result, output = render_stl(tmp_path, probe, fn=0)
            assert (result.returncode == 0 and output.exists()) == occupied
            if not occupied:
                assert "empty" in result.stderr.lower()

    @pytest.mark.parametrize(
        "part,point,occupied",
        [
            ("box", (50, 40, 6.5), False),
            ("box", (51, 40, 6.5), True),
            ("box", (51, 40, 7.5), False),
            ("box", (50, 40, 1.7), False),
            ("box", (50, 40, 0.8), True),
            ("box", (4, 4, 29), False),
            ("box", (5.5, 4, 29), True),
            ("box", (96, 4, 29), False),
            ("box", (4, 76, 29), False),
            ("box", (96, 76, 29), False),
            ("lid", (96, 4, 1), False),
            ("lid", (4, 76, 1), False),
            ("lid", (96, 76, 1), False),
            ("lid", (4, 4, 1), False),
            ("lid", (5.9, 4, 1), True),
        ],
    )
    def test_rendered_fastener_and_mount_sections(self, tmp_path, part, point, occupied):
        c = config(
            mounts=[
                dict(x=50, y=40, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.4, pilot_depth=5.5)
            ]
        )
        geometry = build_box(c) if part == "box" else build_lid(c)
        probe = intersection()(geometry, translate(point)(cube([0.1, 0.1, 0.1])))
        result, output = render_stl(tmp_path, probe)
        assert (result.returncode == 0 and output.exists()) == occupied
        if not occupied:
            assert "empty" in result.stderr.lower()


class TestPhysicalGeometryReferences:
    @pytest.mark.parametrize(
        "part,expected_volume",
        [
            # 80 x 2 x 10 wall section minus a 6 x 2 x 4 opening.
            ("box", 1552.0),
            # 8000 x 2 slab minus four 64-sided holes of radius 1.65 mm.
            ("lid", 15931.6619),
        ],
    )
    def test_rendered_volume_matches_dimensioned_reference(self, tmp_path, part, expected_volume):
        c = config(cutouts=[dict(wall="FRONT", x=40, y=15, width=6, height=4, alignment="LOWER_LEFT")])
        if part == "box":
            geometry = intersection()(build_box(c), translate([10, 0, 10])(cube([80, 5, 10])))
        else:
            geometry = build_lid(c)
        result, output = render_stl(tmp_path, geometry)
        assert result.returncode == 0, result.stderr
        assert mesh_volume(stl_vertices(output)) == pytest.approx(expected_volume, abs=0.05)

    def test_complete_box_matches_dimensioned_bounds_and_volume(self, tmp_path):
        c = config(
            mounts=[
                dict(x=50, y=40, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.4, pilot_depth=5.5)
            ],
            cutouts=[dict(wall="FRONT", x=40, y=15, width=6, height=4, alignment="LOWER_LEFT")],
        )
        result, output = render_stl(tmp_path, build_box(c))
        assert result.returncode == 0, result.stderr
        vertices = stl_vertices(output)
        assert [(min(axis), max(axis)) for axis in zip(*vertices, strict=True)] == [
            (0, 100),
            (0, 80),
            (0, 30),
        ]

        # Integrate the radius-4 boss disk over the interior x,y >= 2.
        def integral(x):
            return (x * math.sqrt(max(0, 16 - x * x)) + 16 * math.asin(x / 4)) / 2

        crossing = math.sqrt(12)
        area = integral(4) - integral(-2) + 2 * (crossing + 2) + integral(4) - integral(crossing)
        area += 2 * (8 - (integral(0) - integral(-2)))  # projected strips outside the disk
        expected = (
            100 * 80 * 30
            - 96 * 76 * 28
            + 4 * area * 28
            - 4 * math.pi * 1.25**2 * 8
            + math.pi * 2**2 * 5
            - math.pi * 0.8**2 * 5.5
            - 6 * 2 * 4
        )
        assert mesh_volume(vertices) == pytest.approx(expected, abs=8)

    @pytest.mark.parametrize("style", ["ROUNDED", "CHAMFERED"])
    @pytest.mark.parametrize("size", [0, 1])
    @pytest.mark.parametrize("wall", [2, 5])
    def test_fastener_axes_are_one_boss_radius_from_outside(self, tmp_path, style, size, wall):
        c = config(wall_thickness=wall, edge_style=style, edge_size=size)
        for part in (build_box, build_lid):
            geometry = part(c)
            for x, y in [(4, 4), (96, 4), (4, 76), (96, 76)]:
                probe = intersection()(
                    geometry, translate([x - 0.05, y - 0.05, 1 if part == build_lid else 29])(cube([0.1] * 3))
                )
                result, _ = render_stl(tmp_path, probe, fn=16)
                assert result.returncode != 0 and "empty" in result.stderr.lower()

    @pytest.mark.parametrize("style", ["ROUNDED", "CHAMFERED"])
    def test_boss_inside_wall_preserves_outside_corner_and_pilot_support(self, tmp_path, style):
        geometry = build_box(config(wall_thickness=5, edge_size=1, edge_style=style))
        for x, y in [(0.05, 0.05), (99.85, 0.05), (0.05, 79.85), (99.85, 79.85)]:
            probe = intersection()(geometry, translate([x, y, 29])(cube([0.1] * 3)))
            result, _ = render_stl(tmp_path, probe, fn=16)
            assert result.returncode != 0 and "empty" in result.stderr.lower()
        for x, y in [(5.5, 4), (94.4, 4), (5.5, 76), (94.4, 76)]:
            probe = intersection()(geometry, translate([x, y, 29])(cube([0.1] * 3)))
            result, _ = render_stl(tmp_path, probe, fn=16)
            assert result.returncode == 0, result.stderr


class TestRenderedLayout:
    @pytest.mark.parametrize(
        "rotation,x,y", [(0, 20, 22), (90, 23, 20), (-90, 22, 30), (45, 15 + 8 / math.sqrt(2), 15 + 12 / math.sqrt(2))]
    )
    def test_rotated_mount_and_pilot_share_transformed_position(self, tmp_path, rotation, x, y):
        cfg = load_config("config/air_exchanger.yaml")
        component = dict(
            x=-50,
            y=-50,
            width=20,
            depth=15,
            rotation=rotation,
            alignment="LOWER_LEFT",
            mounts=[dict(x=5, y=7, screw_diameter=2, height=5, wall_thickness=1.5, pilot_allowance=0.3, pilot_depth=4)],
        )
        cfg = type(cfg).model_validate(cfg.model_dump() | {"components": [component], "cutouts": []})
        geometry = build_box(cfg)
        for dx, occupied in [(0, False), (1.5, True)]:
            probe = intersection()(geometry, translate([x + dx - 0.025, y - 0.025, 6])(cube([0.05, 0.05, 0.1])))
            result, output = render_stl(tmp_path, probe, fn=32)
            assert (result.returncode == 0 and output.exists()) == occupied, result.stderr
            if not occupied:
                assert "empty" in result.stderr.lower()

    def test_multi_component_rotated_aligned_mount_is_rendered(self, tmp_path):
        cfg = load_config("config/air_exchanger.yaml")
        mount = dict(x=5, y=7, screw_diameter=2, height=5, wall_thickness=1.5, pilot_allowance=0.3, pilot_depth=4)
        components = [
            dict(x=0, y=0, width=10, depth=10, alignment="LOWER_LEFT"),
            dict(x=50, y=50, width=20, depth=15, rotation=30, alignment="UPPER_RIGHT", mounts=[mount]),
        ]
        cfg = type(cfg).model_validate(cfg.model_dump() | {"components": components, "cutouts": []})
        # Upper-right anchor minus the rotated AABB size, plus the rotated local mount.
        x = 15 + 50 - 20 * math.cos(math.pi / 6) + 5 * math.cos(math.pi / 6) - 7 * math.sin(math.pi / 6)
        y = (
            15
            + 50
            - (20 * math.sin(math.pi / 6) + 15 * math.cos(math.pi / 6))
            + 5 * math.sin(math.pi / 6)
            + 7 * math.cos(math.pi / 6)
        )
        for dx, occupied in [(0, False), (1.5, True)]:
            probe = intersection()(build_box(cfg), translate([x + dx - 0.025, y - 0.025, 6])(cube([0.05, 0.05, 0.1])))
            result, output = render_stl(tmp_path, probe, fn=32)
            assert (result.returncode == 0 and output.exists()) == occupied, result.stderr
            if not occupied:
                assert "empty" in result.stderr.lower()

    @pytest.mark.parametrize("part", [build_box, build_lid])
    @pytest.mark.parametrize("change", ["rotation", "position", "padding"])
    def test_mutated_layout_changes_rendered_dimensions(self, tmp_path, part, change):
        cfg = load_config("config/air_exchanger.yaml")
        components = [
            dict(x=0, y=0, width=20, depth=10, alignment="LOWER_LEFT"),
            dict(x=40, y=30, width=20, depth=10, alignment="LOWER_LEFT"),
        ]
        cfg = type(cfg).model_validate(cfg.model_dump() | {"components": components, "cutouts": []})
        before = (cfg.width, cfg.depth)
        if change == "rotation":
            cfg.components[1].rotation = 45
        elif change == "position":
            cfg.components[1].x += 10
        else:
            cfg.padding += 5
        after = (cfg.width, cfg.depth)
        assert after != before
        result, output = render_stl(tmp_path, part(cfg), fn=16)
        assert result.returncode == 0, result.stderr
        vertices = stl_vertices(output)
        assert (max(v[0] for v in vertices), max(v[1] for v in vertices)) == pytest.approx(after, abs=0.001)


@pytest.mark.parametrize("style", ["ROUNDED", "CHAMFERED"])
def test_deep_registration_clears_treated_floor(tmp_path, style):
    registration = dict(depth=27.9, thickness=1.2, clearance=0.25)
    with pytest.raises(ValueError, match="registration.*floor"):
        config(registration=registration, edge_style=style, edge_size=1)
    c = config(registration=registration | {"depth": 26.99}, edge_style=style, edge_size=1)
    lid = translate([0, c.depth, c.height + c.lid.thickness])(rotate([180, 0, 0])(build_lid(c)))
    result, output = render_stl(tmp_path, intersection()(build_box(c), lid), fn=32)
    if result.returncode == 0:
        assert {v[2] for v in stl_vertices(output)} == {c.height}
    else:
        assert "empty" in result.stderr.lower()


@pytest.mark.parametrize("style", ["ROUNDED", "CHAMFERED"])
@pytest.mark.parametrize("thickness,edge_size", [(0.005, 0), (2, 0), (2, 1)])
def test_registered_lid_is_one_watertight_mesh(tmp_path, style, thickness, edge_size):
    c = config(
        registration=dict(depth=2, thickness=1.2, clearance=0.25),
        edge_style=style,
        edge_size=edge_size,
        lid_thickness=thickness,
    )
    result, output = render_stl(tmp_path, build_lid(c), fn=32)
    assert result.returncode == 0, result.stderr
    vertices = stl_vertices(output)
    assert [(min(axis), max(axis)) for axis in zip(*vertices, strict=True)] == [
        (0, 100),
        (0, 80),
        (0, thickness + 2),
    ]
    triangles = [vertices[i : i + 3] for i in range(0, len(vertices), 3)]
    edges = {}
    for i, triangle in enumerate(triangles):
        for a, b in zip(triangle, triangle[1:] + triangle[:1], strict=True):
            edges.setdefault(tuple(sorted((a, b))), []).append(i)
    assert all(len(faces) == 2 for faces in edges.values())
    neighbors = [set() for _ in triangles]
    for a, b in edges.values():
        neighbors[a].add(b)
        neighbors[b].add(a)
    seen, pending = set(), [0]
    while pending:
        face = pending.pop()
        if face not in seen:
            seen.add(face)
            pending.extend(neighbors[face] - seen)
    assert len(seen) == len(triangles)


@pytest.mark.parametrize("wall", ["FRONT", "BACK", "LEFT", "RIGHT"])
def test_registered_rim_cutout_opens_each_wall_and_protects_bosses(tmp_path, wall):
    registration = dict(depth=2, thickness=1.2, clearance=0.25)
    cutout = dict(wall=wall, x=40, y=27, width=5, height=3, alignment="LOWER_LEFT")
    c = config(registration=registration, cutouts=[cutout])
    x, y = {"FRONT": (41, 0.5), "BACK": (59, 79.5), "LEFT": (0.5, 39), "RIGHT": (99.5, 41)}[wall]
    probe = intersection()(build_box(c), translate([x, y, 29.9])(cube([0.1] * 3)))
    result, _ = render_stl(tmp_path, probe)
    assert result.returncode != 0 and "empty" in result.stderr.lower()
    with pytest.raises(ValueError, match="boss"):
        config(registration=registration, cutouts=[cutout | {"x": 4}])


@pytest.mark.parametrize("style", ["ROUNDED", "CHAMFERED"])
@pytest.mark.parametrize("point", [(50, 0.1, 0.1), (50, 2.1, 3), (7.9, 2.3, 3)])
def test_registered_lid_empty_profile_probes_report_empty(tmp_path, style, point):
    c = config(registration=dict(depth=2, thickness=1.2, clearance=0.25), edge_style=style, edge_size=1)
    probe = intersection()(build_lid(c), translate(point)(cube([0.05] * 3)))
    result, _ = render_stl(tmp_path, probe, fn=32)
    assert result.returncode != 0 and "empty" in result.stderr.lower()


class TestExampleGeometry:
    @pytest.mark.parametrize("style", ["ROUNDED", "CHAMFERED"])
    def test_example_rendered_openings_and_mount_pilots(self, tmp_path, style):
        cfg = load_config("config/air_exchanger.yaml")
        cfg.edges.style = style
        geometry = build_box(cfg)
        result, output = render_stl(tmp_path, geometry, fn=32)
        assert result.returncode == 0, result.stderr
        assert [(min(axis), max(axis)) for axis in zip(*stl_vertices(output), strict=True)] == [
            (0, 161),
            (0, 79),
            (0, 30),
        ]
        points = [
            ((1, 39.5, 20), False),
            ((1, 31.8, 20), True),
            ((80, 78, 15), False),
            ((74.8, 78, 15), True),
            ((127.5, 78, 15), False),
            ((114.8, 78, 15), True),
        ]
        for x, y, radius in [(144, 17, 1.25), (144, 62, 0.85), (111, 17, 1.25), (111, 62, 0.85)]:
            points.extend([((x, y, 6), False), ((x + 1.05, y, 6), radius == 0.85), ((x + 2, y, 6), True)])
        for point, occupied in points:
            probe = intersection()(geometry, translate(point)(cube([0.05] * 3)))
            result, output = render_stl(tmp_path, probe, fn=32)
            assert (result.returncode == 0 and output.exists()) == occupied, (point, result.stderr)
            if not occupied:
                assert "empty" in result.stderr.lower()
