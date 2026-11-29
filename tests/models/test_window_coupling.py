import math
import shutil
from collections import Counter

import pytest
from pydantic import ValidationError

from forge.models import window_coupling, window_crank_fit, window_motor_fit
from forge.render import render
from tests.models.test_window_fit_gauges import occupied

requires_openscad = pytest.mark.skipif(shutil.which("openscad") is None, reason="OpenSCAD required")


@requires_openscad
def test_default_sockets_and_solid_gap(tmp_path):
    part = window_coupling.build()
    points = [
        (0, 0, 0),
        (0, 0, 11.8),
        (0, 0, 12.1),
        (0, 0, 19.8),
        (0, 0, 20.1),
        (0, 0, 30.8),
        (-2, 0, 1),
        (2.8, 0, 1),
        (4.5, 0, 25),
        (4.5 * math.cos(math.radians(15)), 4.5 * math.sin(math.radians(15)), 25),
    ]
    assert [occupied(part, x, y, tmp_path, z) for x, y, z in points] == [
        False,
        False,
        True,
        True,
        False,
        False,
        True,
        False,
        False,
        True,
    ]


@requires_openscad
def test_crank_entrance_relief_is_smooth_for_last_2mm_only(tmp_path):
    part = window_coupling.build()
    slot_points = [(4.5 * math.cos(math.radians(a)), 4.5 * math.sin(math.radians(a))) for a in (0, 90, 180)]
    tooth_points = [(4.5 * math.cos(math.radians(a)), 4.5 * math.sin(math.radians(a))) for a in (15, 105, 195)]
    # Inside the top 2 mm relief both slots and teeth are cut away: smooth bore.
    assert [occupied(part, x, y, tmp_path, z=30) for x, y in slot_points + tooth_points] == [False] * 6
    # Below the relief the spline keeps its teeth between the slots.
    assert [occupied(part, x, y, tmp_path, z=28.5) for x, y in slot_points + tooth_points] == [
        False,
        False,
        False,
        True,
        True,
        True,
    ]


@requires_openscad
def test_exterior_tapers_from_20_to_22_over_first_4mm_then_stays_full(tmp_path):
    part = window_coupling.build()
    # (z, radius just inside the wall, radius just outside it)
    probes = [(0, 9.9), (0, 10.1), (2, 10.4), (2, 10.6), (4, 10.9), (4, 11.1), (10, 10.9), (10, 11.1)]
    assert [occupied(part, r, 0, tmp_path, z=z) for z, r in probes] == [True, False] * 4


@requires_openscad
def test_gap_changes_only_crank_position(tmp_path):
    part = window_coupling.build(window_coupling.Params(shaft_tip_gap=3))
    assert [occupied(part, 0, 0, tmp_path, z) for z in (11.8, 12.1, 14.8, 15.1, 23.8)] == [
        False,
        True,
        True,
        False,
        False,
    ]


@pytest.mark.parametrize("gap", [0, -1, float("inf"), float("-inf"), float("nan")])
def test_gap_must_be_positive_and_finite(gap):
    with pytest.raises(ValidationError):
        window_coupling.Params(shaft_tip_gap=gap)


@pytest.mark.parametrize(
    ("params", "length"), [(window_coupling.Params(), 31), (window_coupling.Params(shaft_tip_gap=3), 26)]
)
@requires_openscad
def test_rendered_length_tracks_shaft_tip_gap(tmp_path, params, length):
    path = render(window_coupling.build(params), "coupling", out_dir=tmp_path, show=False)
    z_values = [float(line.split()[3]) for line in path.read_text().splitlines() if line.strip().startswith("vertex ")]
    assert (min(z_values), max(z_values)) == (0, length)


@pytest.mark.parametrize("params", [window_coupling.Params(), window_coupling.Params(shaft_tip_gap=3)])
@requires_openscad
def test_render_is_one_closed_connected_solid(tmp_path, params):
    path = render(window_coupling.build(params), "coupling", out_dir=tmp_path, show=False)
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


@requires_openscad
def test_socket_profiles_match_gauge_profiles(tmp_path):
    part = window_coupling.build()
    # (3.15, 0) and (-1.65, 0) sit between the 0.1 and 0.2 clearance profiles.
    motor_points = [(0, 0), (-1.8, 0), (-1.5, 0), (3.0, 0), (3.3, 0), (0, 3.0), (3.15, 0), (-1.65, 0)]
    crank_points = [
        (r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for r in (4.0, 4.5, 4.9) for a in (0, 15, 30)
    ]
    for gauge, points, z in (
        (window_motor_fit.build(), motor_points, 1),
        (window_crank_fit.build(), crank_points, 25),
    ):
        assert [occupied(part, x, y, tmp_path, z) for x, y in points] == [
            occupied(gauge, x, y, tmp_path) for x, y in points
        ]


@requires_openscad
def test_smaller_motor_clearance_socket_is_tighter_than_default_gauge(tmp_path):
    part = window_coupling.build(window_coupling.Params(motor_clearance=0.1))
    gauge = window_motor_fit.build()
    # Inside the 0.2-clearance gauge opening but outside the 0.1-clearance socket.
    points = [(3.15, 0), (-1.65, 0)]
    assert [occupied(part, x, y, tmp_path, z=1) for x, y in points] == [True, True]
    assert [occupied(gauge, x, y, tmp_path) for x, y in points] == [False, False]


@requires_openscad
def test_motor_clearance_change_leaves_crank_and_gap_unchanged(tmp_path):
    loose = window_coupling.build(window_coupling.Params(motor_clearance=0.4))
    # Empty in the 0.4 socket but occupied by the 0.2-clearance default.
    assert [occupied(loose, x, y, tmp_path, z=1) for x, y in [(3.3, 0), (-1.8, 0)]] == [False, False]
    standard = window_coupling.build()
    assert [occupied(standard, x, y, tmp_path, z=1) for x, y in [(3.3, 0), (-1.8, 0)]] == [True, True]
    assert [occupied(loose, 0, 0, tmp_path, z) for z in (11.8, 12.1, 19.8, 20.1, 30.8)] == [
        False,
        True,
        True,
        False,
        False,
    ]
    assert [
        occupied(loose, r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), tmp_path, z=25)
        for r in (4.5, 4.9)
        for a in (0, 15)
    ] == [False, True, True, True]


@pytest.mark.parametrize("clearance", [0, -1, float("inf"), float("-inf"), float("nan")])
def test_motor_clearance_must_be_positive_and_finite(clearance):
    with pytest.raises(ValidationError):
        window_coupling.Params(motor_clearance=clearance)


@requires_openscad
def test_pilot_holes_pass_through_negative_x_wall_into_sockets(tmp_path):
    part = window_coupling.build()
    # Hole axis on the -X face at each socket's mid-depth: cut through the wall.
    assert [occupied(part, x, 0, tmp_path, z=6) for x in (-10.9, -8, -4, -1)] == [False] * 4
    assert [occupied(part, x, 0, tmp_path, z=25.5) for x in (-10.9, -8, -5, -3)] == [False] * 4
    # 2.5 nominal: wall beside the hole stays solid on both sides of the axis.
    assert [occupied(part, -8, dy, tmp_path, z=6) for dy in (-1.4, 1.4)] == [True, True]
    assert [occupied(part, -8, dy, tmp_path, z=25.5) for dy in (-1.4, 1.4)] == [True, True]


@requires_openscad
def test_pilot_holes_centered_in_socket_depths(tmp_path):
    part = window_coupling.build()
    # Symmetric span about each socket's mid-depth; solid just beyond the hole.
    assert [occupied(part, -8, 0, tmp_path, z) for z in (4.5, 5.3, 6, 6.7, 7.5)] == [True, False, False, False, True]
    assert [occupied(part, -8, 0, tmp_path, z) for z in (24, 24.8, 25.5, 26.2, 27)] == [True, False, False, False, True]


@requires_openscad
def test_pilot_holes_avoid_central_gap_and_opposite_wall(tmp_path):
    part = window_coupling.build()
    # Central 8 mm gap and +X outer wall stay solid along the hole paths.
    assert [occupied(part, -8, 0, tmp_path, z) for z in (12.5, 19.5)] == [True, True]
    assert [occupied(part, x, 0, tmp_path, z=6) for x in (3.4, 10.9)] == [True, True]
    assert [occupied(part, x, 0, tmp_path, z=25.5) for x in (5.2, 10.9)] == [True, True]


@requires_openscad
def test_crank_pilot_stops_inside_socket_keeps_opposite_tooth_solid(tmp_path):
    part = window_coupling.build()
    # The hole runs unbroken from the -X face through the near wall into the socket.
    assert [occupied(part, x, 0, tmp_path, z=25.5) for x in (-10.9, -8, -5.5, -4.0)] == [False] * 4
    # Material backing the opposite slot, past the 4.85 tip radius, stays solid.
    assert [occupied(part, 4.9, dy, tmp_path, z=25.5) for dy in (0, -0.9, 0.9)] == [True] * 3
    assert occupied(part, 5.2, 0, tmp_path, z=25.5) is True
