from unittest.mock import MagicMock, patch

import pytest
from OCP.RWStl import RWStl
from solid2 import cube

from forge.render import _project_root, default_out_dir, render


def test_project_root_contains_pyproject():
    root = _project_root()
    assert (root / "pyproject.toml").exists()


def test_default_out_dir(tmp_path):
    out = default_out_dir("my_model")
    assert out == _project_root() / "build" / "my_model"


def test_render_writes_scad_and_returns_stl_path(tmp_path):
    model = cube([1, 1, 1])

    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stderr="")
        stl_path = render(model, name="test_cube", out_dir=tmp_path, show=False)

    scad_path = tmp_path / "test_cube.scad"
    assert scad_path.exists(), "SCAD file should be written"
    assert stl_path == tmp_path / "test_cube.stl"
    mock_run.assert_called_once()
    args = mock_run.call_args[0][0]
    assert args[0] == "openscad"
    assert str(stl_path) in args
    assert str(scad_path) in args


def test_render_exports_cube_with_expected_stl_bounds(tmp_path):
    stl = render(cube([1, 2, 3]), "cube", out_dir=tmp_path / "nested", show=False)
    mesh = RWStl.ReadFile_s(str(stl))
    vertices = [mesh.Node(i).Coord() for i in range(1, mesh.NbNodes() + 1)]
    bounds = [(min(axis), max(axis)) for axis in zip(*vertices, strict=True)]
    assert bounds == [(0.0, 1.0), (0.0, 2.0), (0.0, 3.0)]


def test_render_raises_on_openscad_failure(tmp_path):
    model = cube([1, 1, 1])

    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=1, stderr="some openscad error")
        with pytest.raises(RuntimeError, match="OpenSCAD failed"):
            render(model, name="test_cube", out_dir=tmp_path, show=False)


def test_render_opens_openscad_when_show_true(tmp_path):
    model = cube([1, 1, 1])

    with patch("subprocess.run") as mock_run, patch("subprocess.Popen") as mock_popen:
        mock_run.return_value = MagicMock(returncode=0, stderr="")
        render(model, name="test_cube", out_dir=tmp_path, show=True)

    popen_args = mock_popen.call_args[0][0]
    assert str(tmp_path / "test_cube.scad") in popen_args


def test_render_creates_out_dir(tmp_path):
    model = cube([1, 1, 1])
    nested = tmp_path / "a" / "b" / "c"

    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stderr="")
        render(model, name="x", out_dir=nested, show=False)

    assert nested.is_dir()
