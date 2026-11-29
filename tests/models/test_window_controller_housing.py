import math
import shutil
from collections import Counter

import pytest
from solid2 import cube

from forge.models import window_controller_body, window_controller_panel
from forge.render import render

pytestmark = pytest.mark.skipif(shutil.which("openscad") is None, reason="OpenSCAD required")


def occupied(model, point, tmp_path):
    try:
        render(model * cube([0.1, 0.1, 0.1], center=True).translate(*point), "probe", out_dir=tmp_path, show=False)
    except RuntimeError as exc:
        if "Current top level object is empty" in str(exc):
            return False
        raise
    return True


def test_body_is_hollow_and_has_floor_and_walls(tmp_path):
    model = window_controller_body.build()
    assert [occupied(model, p, tmp_path) for p in [(0, 30, 10), (0, 30, 1), (0, 1, 15)]] == [False, True, True]


def test_side_extensions_start_flush_at_rear_and_project_toward_window(tmp_path):
    p = window_controller_body.Params()
    body = window_controller_body.build(p)
    points = [(x, y, 2) for x in (-p.width / 2 + 5, p.width / 2 - 5) for y in (1, 30, 49, 75)]
    assert [occupied(body, point, tmp_path) for point in points] == [True] * 8
    assert [occupied(body, (x, y, 2), tmp_path) for x in (-p.width / 2 + 5, p.width / 2 - 5) for y in (-0.1, 76.1)] == [
        False
    ] * 4
    assert [occupied(body, (x, 60, 2), tmp_path) for x in (-p.width / 2 - 1, p.width / 2 + 1)] == [False] * 2


def test_panel_screw_holes_match_body_pilots_at_default_and_adjusted_angle(tmp_path):
    for angle in (47, 40):
        p = window_controller_body.Params(angle=angle)
        body = window_controller_body.build(p)
        panel = window_controller_panel.build(p)
        length = p.depth / math.cos(math.radians(angle))
        a = math.radians(angle)
        points = [(x, t) for x in (-p.width / 2 + 5, p.width / 2 - 5) for t in (15, length - 15)]
        assert [occupied(panel, (x, t, 1), tmp_path) for x, t in points] == [False] * 4
        assert [
            occupied(
                body,
                (
                    x,
                    t * math.cos(a) - d * math.sin(a),
                    p.short_height + p.depth * math.tan(a) - t * math.sin(a) - d * math.cos(a),
                ),
                tmp_path,
            )
            for d in (0, 1, 6.5)
            for x, t in points
        ] == [False] * 8 + [True] * 4


def test_default_compact_geometry_and_assumed_crank_tip_alignment():
    p = window_controller_body.Params()
    assert p.angle == 47
    angle = math.radians(p.angle)
    height = p.short_height + p.depth * math.tan(angle)
    motor_face_height = height - (p.shelf_position - 2) * math.sin(angle) + p.shaft_offset * math.cos(angle)
    face_to_crank_tip = (motor_face_height - 36) / math.sin(angle)
    assert (p.depth, round(height, 2), round(face_to_crank_tip, 1)) == (50, 68.62, 21.2)


@pytest.mark.parametrize("depth,width,short_height,angle", [(50, 136, 15, 47), (85, 150, 22, 40)])
def test_truncated_body_geometry_and_unperforated_floor(tmp_path, depth, width, short_height, angle):
    p = window_controller_body.Params(depth=depth, width=width, short_height=short_height, angle=angle)
    body = window_controller_body.build(p)
    top = short_height + depth * math.tan(math.radians(angle))
    points = [
        (0, depth - 1, short_height - 1),
        (0, depth - 1, short_height + 2),
        (0, 1, top - 3),
        (0, 1, top + 1),
        (0, depth / 2, 1),
        (width / 2 - 1, depth / 2, 5),
        (0, depth / 2, 5),
    ]
    assert [occupied(body, point, tmp_path) for point in points] == [True, False, True, False, True, True, False]


def test_floor_has_no_sill_mounting_holes(tmp_path):
    p = window_controller_body.Params()
    floor = cube([p.width, p.depth, 1]).translate(-p.width / 2, 0, 1)
    with pytest.raises(RuntimeError, match="Current top level object is empty"):
        render(floor - window_controller_body.build(p), "floor_gaps", out_dir=tmp_path, show=False)


def test_panel_screw_clearance_diameters_at_both_faces(tmp_path):
    p = window_controller_body.Params()
    panel = window_controller_panel.build(p)
    length = p.depth / math.cos(math.radians(p.angle))
    points = [(x, t) for x in (-p.width / 2 + 5, p.width / 2 - 5) for t in (15, length - 15)]
    assert [
        occupied(panel, (x + offset, t, z), tmp_path)
        for z in (0.1, p.panel_thickness - 0.1)
        for x, t in points
        for offset in (1.5, 1.9)
    ] == [False, True] * 8


def test_shelf_clearance_diameters_at_both_faces(tmp_path):
    p = window_controller_body.Params()
    panel = window_controller_panel.build(p)
    points = [(x, z, offset) for x in (p.shaft_x - 9, p.shaft_x + 24) for z in (12.5, 31) for offset in (1.5, 1.9)]
    points += [(p.shaft_x, p.shaft_offset, offset) for offset in (5.8, 6.2)]
    assert [
        occupied(panel, (x + offset, y, z), tmp_path)
        for y in (p.shelf_position - 1.9, p.shelf_position + 1.9)
        for x, z, offset in points
    ] == [False, True] * 10


@pytest.mark.parametrize("model", [window_controller_body, window_controller_panel])
def test_body_and_panel_each_form_one_connected_manifold_mesh(tmp_path, model):
    path = render(model.build(), "mesh", out_dir=tmp_path, show=False)
    vertices = [tuple(line.split()[1:]) for line in path.read_text().splitlines() if line.strip().startswith("vertex ")]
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
    assert (set(edges.values()), len(seen) == len(adjacency)) == ({2}, True)


def test_motor_face_pattern_and_offset_shaft_openings(tmp_path):
    panel = window_controller_panel.build()
    points = [(x, 45, z) for x in (-33.5, -0.5) for z in (12.5, 31)]
    points += [(-24.5, 45, 21), (-16.5, 45, 21)]
    assert [occupied(panel, point, tmp_path) for point in points] == [False] * 5 + [True]


def test_shelf_has_triangular_support_on_motor_side_outside_assumed_motor_envelope(tmp_path):
    panel = window_controller_panel.build()
    points = [(-41.5, 30, 10), (-41.5, 20, 20), (-41.5, 48, 5), (-39.2, 40, 5), (-50, 40, 5)]
    assert [occupied(panel, point, tmp_path) for point in points] == [True, False, False, False, False]


def test_motor_side_has_tool_clearance_near_gearbox_screws(tmp_path):
    panel = window_controller_panel.build()
    for z in (12.5, 31):
        tool_space = cube([8, 24, 8]).translate(-37.5, 18, z - 4)
        with pytest.raises(RuntimeError, match="Current top level object is empty"):
            render(panel * tool_space, "tool_space", out_dir=tmp_path, show=False)


def test_assumed_motor_envelope_clears_panel_and_housing_edges():
    p = window_controller_body.Params()
    assert (
        p.shaft_offset - 17 - p.panel_thickness >= 1,
        -p.width / 2 <= p.shaft_x - 14.5 - 1,
        p.width / 2 >= p.shaft_x + 63.5 + 1,
    ) == (
        True,
        True,
        True,
    )


def test_assumed_motor_envelope_does_not_intersect_panel_or_gusset(tmp_path):
    panel = window_controller_panel.build()
    envelope = cube([78, 42.9, 32]).translate(-39, 0, 4)
    with pytest.raises(RuntimeError, match="Current top level object is empty"):
        render(panel * envelope, "motor_envelope", out_dir=tmp_path, show=False)


def test_shelf_spans_panel_width_and_gusset_joins_panel_and_face(tmp_path):
    p = window_controller_body.Params()
    panel = window_controller_panel.build(p)
    points = [
        (-p.width / 2 + 0.5, 45, 35),
        (p.width / 2 - 0.5, 45, 35),
        (-p.width / 2 - 0.5, 45, 35),
        (p.width / 2 + 0.5, 45, 35),
        (-41.5, 30, 3),
        (-41.5, 43, 8),
    ]
    assert [occupied(panel, point, tmp_path) for point in points] == [True, True, False, False, True, True]
