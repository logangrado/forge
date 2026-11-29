import pytest
from build123d import Box, Cylinder, Pos, export_stl
from OCP.RWStl import RWStl

from forge.models.window_controller.foot import build_foot
from tests.models.reference_cases import REFERENCES
from tests.models.stl_equal import assert_stl_equal


def _split_triangles(source, destination):
    mesh = RWStl.ReadFile_s(str(source))
    lines = ["solid split"]
    for i in range(1, mesh.NbTriangles() + 1):
        points = [mesh.Node(index).Coord() for index in mesh.Triangle(i).Get()]
        center = tuple(sum(axis) / 3 for axis in zip(*points))
        for j in range(3):
            lines.append("facet normal 0 0 0\nouter loop")
            for point in (points[j], points[(j + 1) % 3], center):
                lines.append("vertex " + " ".join(map(str, point)))
            lines.append("endloop\nendfacet")
    lines.append("endsolid split")
    destination.write_text("\n".join(lines))


@pytest.mark.parametrize("actual_model", [False, True])
def test_accepts_equivalent_differently_triangulated_surfaces(tmp_path, actual_model):
    a, b = tmp_path / "a.stl", tmp_path / "b.stl"
    if actual_model:
        a = REFERENCES / "window_foot.stl"
    else:
        export_stl(Box(10, 10, 10), a)
    _split_triangles(a, b)
    assert_stl_equal(a, b)


@pytest.mark.parametrize(
    "shape",
    [
        Pos(0.2, 0, 0) * Box(10, 10, 10),
        Box(12, 10, 10),
        Box(8, 10, 10),
        Box(10, 10, 10) - Cylinder(1, 20),
    ],
)
def test_rejects_changed_surfaces_in_both_directions(tmp_path, shape):
    a, b = tmp_path / "a.stl", tmp_path / "b.stl"
    export_stl(Box(10, 10, 10), a)
    export_stl(shape, b)
    with pytest.raises(AssertionError, match="distance"):
        assert_stl_equal(a, b)
    with pytest.raises(AssertionError, match="distance"):
        assert_stl_equal(b, a)


@pytest.mark.parametrize("content", [b"", b"not an stl"])
def test_rejects_empty_or_invalid_stl(tmp_path, content):
    bad = tmp_path / "bad.stl"
    good = tmp_path / "good.stl"
    bad.write_bytes(content)
    export_stl(Box(1, 1, 1), good)
    with pytest.raises(AssertionError):
        assert_stl_equal(bad, good)


def test_detects_actual_coupling_clearance_change():
    with pytest.raises(AssertionError, match="distance"):
        assert_stl_equal(REFERENCES / "window_coupling.stl", REFERENCES / "window_coupling_clearance.stl")


def test_rejects_open_mesh(tmp_path):
    bad = tmp_path / "open.stl"
    bad.write_text(
        "solid open\nfacet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 1 0 0\nvertex 0 1 0\nendloop\nendfacet\nendsolid open"
    )
    with pytest.raises(AssertionError, match="invalid STL mesh"):
        assert_stl_equal(bad, REFERENCES / "window_foot.stl")


@pytest.mark.parametrize("change", ["translate", "add", "remove", "hole"])
def test_detects_changes_to_actual_window_foot(tmp_path, change):
    foot = build_foot()
    if change == "translate":
        foot = Pos(0.2, 0, 0) * foot
    elif change == "add":
        foot += Pos(0, 206, 20) * Box(2, 2, 2)
    elif change == "remove":
        foot -= Pos(0, 205, 20) * Box(2, 2, 2)
    else:
        foot -= Pos(6, 204, 14) * Cylinder(0.7, 40)
    actual = tmp_path / "changed.stl"
    export_stl(foot, actual, tolerance=0.01, angular_tolerance=0.1)
    with pytest.raises(AssertionError, match="distance"):
        assert_stl_equal(actual, REFERENCES / "window_foot.stl")
