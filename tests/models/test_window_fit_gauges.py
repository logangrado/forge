import math
import shutil
from collections import Counter

import pytest
from solid2 import cube

from forge.models import window_crank_fit, window_motor_fit
from forge.render import render

pytestmark = pytest.mark.skipif(shutil.which("openscad") is None, reason="OpenSCAD required")


def occupied(model, x, y, tmp_path, z=1):
    probe = cube([0.04, 0.04, 0.1]).translate(x - 0.02, y - 0.02, z)
    try:
        render(model * probe, "probe", out_dir=tmp_path, show=False)
    except RuntimeError as exc:
        if "Current top level object is empty" in str(exc):
            return False
        raise
    return True


def test_motor_gauge_has_d_shaped_through_opening(tmp_path):
    gauge = window_motor_fit.build()
    assert [occupied(gauge, x, y, tmp_path) for x, y in [(0, 0), (2.8, 0), (-2, 0), (0, 3.3), (9, 0)]] == [
        False,
        False,
        True,
        True,
        True,
    ]


def test_crank_gauge_has_twelve_straight_tooth_recesses(tmp_path):
    gauge = window_crank_fit.build()
    tooth_points = [(4.5 * math.cos(math.radians(a)), 4.5 * math.sin(math.radians(a))) for a in range(0, 360, 30)]
    gap_points = [(4.5 * math.cos(math.radians(a)), 4.5 * math.sin(math.radians(a))) for a in range(15, 360, 30)]
    assert [occupied(gauge, x, y, tmp_path) for x, y in tooth_points + gap_points] == ([False] * 12 + [True] * 12)


def test_clearance_changes_motor_opening(tmp_path):
    tight = window_motor_fit.build(window_motor_fit.Params(clearance=0))
    loose = window_motor_fit.build(window_motor_fit.Params(clearance=0.4))
    assert [occupied(model, 3.2, 0, tmp_path) for model in (tight, loose)] == [True, False]


def test_clearance_changes_crank_tooth_opening(tmp_path):
    tight = window_crank_fit.build(window_crank_fit.Params(clearance=0))
    loose = window_crank_fit.build(window_crank_fit.Params(clearance=0.4))
    assert [occupied(model, 4.9, 0, tmp_path) for model in (tight, loose)] == [True, False]


def test_zero_clearance_crank_gauge_has_manifold_surface(tmp_path):
    path = render(window_crank_fit.build(window_crank_fit.Params(clearance=0)), "zero", out_dir=tmp_path, show=False)
    vertices = [tuple(line.split()[1:]) for line in path.read_text().splitlines() if line.strip().startswith("vertex ")]
    edges = Counter(
        tuple(sorted((vertices[i + j], vertices[i + (j + 1) % 3])))
        for i in range(0, len(vertices), 3)
        for j in range(3)
    )
    assert vertices and set(edges.values()) == {2}


def test_motor_flat_boundary_and_both_faces(tmp_path):
    gauge = window_motor_fit.build()
    assert [occupied(gauge, x, 0, tmp_path, z) for z in (0, 2.9) for x in (-1.8, -1.6, 3.1, 3.3)] == [
        True,
        False,
        False,
        True,
    ] * 2


def test_crank_root_width_tip_and_both_faces(tmp_path):
    gauge = window_crank_fit.build(window_crank_fit.Params(clearance=0))
    points = [
        (0, 0),
        (3.95 * math.cos(math.radians(15)), 3.95 * math.sin(math.radians(15))),
        (4.15 * math.cos(math.radians(15)), 4.15 * math.sin(math.radians(15))),
        (4.4, 0.4),
        (4.4, 0.6),
        (4.55, 0),
        (4.75, 0),
    ]
    assert [occupied(gauge, x, y, tmp_path, z) for z in (0, 2.9) for x, y in points] == [
        False,
        False,
        True,
        False,
        True,
        False,
        True,
    ] * 2
