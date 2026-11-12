import math
import subprocess

import pytest
from solid2 import cube, intersection, scad_render, translate

from forge.enclosure import build_box, build_lid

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
            (build_lid, (50, 0.35, 1.60), False),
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
        assembled = box + translate([0, 0, c.height])(lid)
        for x, y in [(5.5, 5.5), (94.5, 5.5), (5.5, 74.5), (94.5, 74.5)]:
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
            width=8.002,
            edge_size=2,
            lid_thickness=4,
            lid_boss_diameter=2.1,
            lid_screw_diameter=0.1,
            lid_pilot_allowance=0.05,
            lid_clearance_allowance=0,
        )
        probe = intersection()(build_box(c), translate([4, 40, 10])(cube([0.001, 0.1, 0.1])))
        result, _ = render_stl(tmp_path, probe)
        assert result.returncode != 0 and "empty" in result.stderr.lower()

    @pytest.mark.parametrize("point", [(2.2, 8.5, 15), (8.5, 2.2, 15), (2.2, 2.2, 15)])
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
            ("box", (5.5, 5.5, 29), False),
            ("box", (7, 5.5, 29), True),
            ("box", (94.5, 5.5, 29), False),
            ("box", (5.5, 74.5, 29), False),
            ("box", (94.5, 74.5, 29), False),
            ("lid", (94.5, 5.5, 1), False),
            ("lid", (5.5, 74.5, 1), False),
            ("lid", (94.5, 74.5, 1), False),
            ("lid", (5.5, 5.5, 1), False),
            ("lid", (7.3, 5.5, 1), True),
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
        # The extended footprint adds two strips and the filled corner.
        segment = 4**2 * math.acos(3.5 / 4) - 3.5 * math.sqrt(4**2 - 3.5**2)
        expected_volume = (
            100 * 80 * 30
            - 96 * 76 * 28  # shell
            + 4 * (math.pi * 4**2 - 2 * segment + 5.14) * 28  # bosses
            - 4 * math.pi * 1.25**2 * 8  # boss pilots
            + math.pi * 2**2 * 5
            - math.pi * 0.8**2 * 5.5  # mount and pilot
            - 6 * 2 * 4  # wall opening
        )
        # Allow for 64-sided rendered circles rather than ideal circles.
        assert mesh_volume(vertices) == pytest.approx(expected_volume, abs=8)
