import math
import shutil
from collections import Counter

import pytest
from solid2 import cube

from forge.models import window_motor_mount
from forge.render import render

pytestmark = pytest.mark.skipif(shutil.which("openscad") is None, reason="OpenSCAD required")


def occupied(model, point, tmp_path):
    probe = cube([0.1, 0.1, 0.1], center=True).translate(*point)
    try:
        render(model * probe, "probe", out_dir=tmp_path, show=False)
    except RuntimeError as exc:
        if "Current top level object is empty" in str(exc):
            return False
        raise
    return True


def face_point(x, y, depth, height=48, angle=30, offset=-8):
    a = math.radians(angle)
    return (x, y * math.sin(a) - depth * math.cos(a), height + (y - offset) * math.cos(a) + (depth - 4) * math.sin(a))


def test_holes_and_shaft_pass_through_in_inclined_face(tmp_path):
    model = window_motor_mount.build()
    points = [(x, y) for x in (-9.125, 9.125) for y in (-16.25, 16.25)]
    points += [(0, -8), (0, 9)]
    assert [occupied(model, face_point(x, y, depth), tmp_path) for depth in (0.5, 3.5) for x, y in points] == [
        False
    ] * 5 + [True] + [False] * 5 + [True]


def test_adjusted_axis_and_pattern_move_openings(tmp_path):
    params = window_motor_mount.Params(face_axis_height=55, shaft_offset_y=-5, hole_spacing_x=20, angle=20)
    model = window_motor_mount.build(params)
    points = [(0, -5), (-10, -16.25), (10, 16.25), (0, 9)]
    assert [occupied(model, face_point(x, y, 2, 55, 20, -5), tmp_path) for x, y in points] == [
        False,
        False,
        False,
        True,
    ]


def test_default_mesh_is_single_connected_manifold_on_flat_base(tmp_path):
    path = render(window_motor_mount.build(), "mount", out_dir=tmp_path, show=False)
    vertices = [
        tuple(map(float, line.split()[1:]))
        for line in path.read_text().splitlines()
        if line.strip().startswith("vertex ")
    ]
    edges = Counter(
        tuple(sorted((vertices[i + j], vertices[i + (j + 1) % 3])))
        for i in range(0, len(vertices), 3)
        for j in range(3)
    )
    adjacency = {}
    for a, b in edges:
        adjacency.setdefault(a, set()).add(b)
        adjacency.setdefault(b, set()).add(a)
    seen, pending = set(), [vertices[0]]
    while pending:
        vertex = pending.pop()
        if vertex not in seen:
            seen.add(vertex)
            pending.extend(adjacency[vertex] - seen)
    assert (set(edges.values()), len(seen) == len(adjacency), min(v[2] for v in vertices)) == ({2}, True, 0)


def test_motor_face_is_clear_and_holes_have_specified_diameters(tmp_path):
    model = window_motor_mount.build()
    points = [
        face_point(14, 15, 4.5),
        face_point(-14, -15, 4.5),
        face_point(9.125 + 1.5, 16.25, 3.9),
        face_point(9.125 + 1.9, 16.25, 3.9),
        face_point(5.8, -8, 3.9),
        face_point(6.2, -8, 3.9),
    ]
    assert [occupied(model, point, tmp_path) for point in points] == [False, False, False, True, False, True]


def test_ribs_stay_on_windowward_side_of_plate(tmp_path):
    model = window_motor_mount.build()
    points = [face_point(x, y, depth) for x in (-14, 14) for y in (-18, 0, 18) for depth in (4.5, 10, 20)]
    assert [occupied(model, point, tmp_path) for point in points] == [False] * len(points)
