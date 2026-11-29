from pathlib import Path

from click.testing import CliRunner
from PIL import Image

from forge.cli import main

REFERENCE = Path("tests/models/references/window_coupling.stl")


def test_snapshots_external_stl_in_standard_views(tmp_path):
    result = CliRunner().invoke(main, ["snapshot", str(REFERENCE.resolve()), "-o", str(tmp_path)])
    assert result.exit_code == 0, result.output
    assert sorted(p.name for p in tmp_path.glob("*.png")) == ["iso.png", "x.png", "y.png", "z.png"]
    assert Image.open(tmp_path / "iso.png").size == (800, 800)


def test_rejects_invalid_stl(tmp_path):
    stl = tmp_path / "bad.stl"
    stl.write_text("not an stl")
    result = CliRunner().invoke(main, ["snapshot", str(stl), "-o", str(tmp_path / "out")])
    assert result.exit_code != 0


def test_custom_camera_and_invalid_camera(tmp_path):
    good = CliRunner().invoke(
        main, ["snapshot", str(REFERENCE), "-o", str(tmp_path), "--camera", "10", "20", "30", "--target", "0", "0", "0"]
    )
    assert good.exit_code == 0, good.output
    assert (tmp_path / "custom.png").exists()
    bad = CliRunner().invoke(
        main,
        ["snapshot", str(REFERENCE), "-o", str(tmp_path / "bad"), "--camera", "0", "0", "0", "--target", "0", "0", "0"],
    )
    assert bad.exit_code != 0


def test_intersecting_triangles_are_depth_tested_independent_of_file_order(tmp_path):
    facets = [
        "facet normal 0 0 0\nouter loop\nvertex -2 -2 -1\nvertex 2 -2 1\nvertex 0 2 0\nendloop\nendfacet\n",
        "facet normal 0 0 0\nouter loop\nvertex -2 -2 1\nvertex 2 -2 -1\nvertex 0 2 0\nendloop\nendfacet\n",
    ]
    for name, order in [("first", facets), ("second", facets[::-1])]:
        stl = tmp_path / f"{name}.stl"
        stl.write_text("solid mesh\n" + "".join(order) + "endsolid mesh\n")
        result = CliRunner().invoke(
            main,
            ["snapshot", str(stl), "-o", str(tmp_path / name), "--camera", "0", "0", "10", "--target", "0", "0", "0"],
        )
        assert result.exit_code == 0, result.output
    first = Image.open(tmp_path / "first/custom.png")
    second = Image.open(tmp_path / "second/custom.png")
    assert first.tobytes() == second.tobytes()
    assert first.getpixel((300, 500)) != first.getpixel((500, 500))


def test_selected_model_part_and_unknown_part(tmp_path):
    result = CliRunner().invoke(
        main,
        [
            "snapshot",
            "window_controller",
            "--part",
            "housing",
            "-o",
            str(tmp_path),
            "--camera",
            "100",
            "-100",
            "-80",
            "--target",
            "0",
            "0",
            "0",
        ],
    )
    assert result.exit_code == 0, result.output
    assert (tmp_path / "custom.png").exists()
    result = CliRunner().invoke(main, ["snapshot", "window_controller", "--part", "missing", "-o", str(tmp_path)])
    assert result.exit_code != 0
    assert "Unknown part" in result.output


def test_rejects_empty_stl_and_incomplete_or_nonfinite_camera(tmp_path):
    empty = tmp_path / "empty.stl"
    empty.write_text("solid empty\nendsolid empty\n")
    assert CliRunner().invoke(main, ["snapshot", str(empty)]).exit_code != 0
    assert CliRunner().invoke(main, ["snapshot", str(REFERENCE), "--camera", "1", "2", "3"]).exit_code != 0
    assert (
        CliRunner()
        .invoke(main, ["snapshot", str(REFERENCE), "--camera", "nan", "2", "3", "--target", "0", "0", "0"])
        .exit_code
        != 0
    )


def test_degenerate_distant_facets_do_not_affect_framing(tmp_path):
    facet = "facet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 10 0 0\nvertex 0 10 0\nendloop\nendfacet\n"
    degenerate = "facet normal 0 0 0\nouter loop\nvertex 1000000 1000000 0\nvertex 1000001 1000001 0\nvertex 1000002 1000002 0\nendloop\nendfacet\n"
    for name, extra in [("plain", ""), ("degenerate", degenerate)]:
        stl = tmp_path / f"{name}.stl"
        stl.write_text("solid mesh\n" + facet + extra + "endsolid mesh\n")
        result = CliRunner().invoke(
            main,
            ["snapshot", str(stl), "-o", str(tmp_path / name), "--camera", "0", "0", "10", "--target", "0", "0", "0"],
        )
        assert result.exit_code == 0, result.output
    assert (
        Image.open(tmp_path / "plain/custom.png").tobytes() == Image.open(tmp_path / "degenerate/custom.png").tobytes()
    )


def test_near_vertical_camera_keeps_z_up(tmp_path):
    # A vertical triangle's high vertex must appear above its low edge.
    stl = tmp_path / "vertical.stl"
    stl.write_text(
        "solid mesh\nfacet normal 0 0 0\nouter loop\nvertex -0.05 0 0\nvertex 0.05 0 0\nvertex 0 0 10\nendloop\nendfacet\nendsolid mesh\n"
    )
    result = CliRunner().invoke(
        main,
        ["snapshot", str(stl), "-o", str(tmp_path / "out"), "--camera", "0", "-0.1", "10", "--target", "0", "0", "0"],
    )
    assert result.exit_code == 0, result.output
    image = Image.open(tmp_path / "out/custom.png")
    assert (image.getpixel((250, 600)) != (245, 245, 245), image.getpixel((250, 200))) == (True, (245, 245, 245))


def test_existing_outputs_are_preflighted_and_overwrite_requires_opt_in(tmp_path):
    (tmp_path / "z.png").write_bytes(b"user file")
    args = ["snapshot", str(REFERENCE), "-o", str(tmp_path)]
    result = CliRunner().invoke(main, args)
    assert result.exit_code != 0
    assert sorted(p.name for p in tmp_path.glob("*.png")) == ["z.png"]
    assert (tmp_path / "z.png").read_bytes() == b"user file"
    result = CliRunner().invoke(main, args + ["--overwrite"])
    assert result.exit_code == 0, result.output
    assert Image.open(tmp_path / "z.png").format == "PNG"
    (tmp_path / "custom.png").symlink_to(tmp_path / "z.png")
    result = CliRunner().invoke(main, args + ["--overwrite", "--camera", "0", "0", "10", "--target", "0", "0", "0"])
    assert result.exit_code != 0
    assert Image.open(tmp_path / "z.png").format == "PNG"


def test_configured_model_instances_rotation_and_hidden_feature(tmp_path):
    model = tmp_path / "model"
    model.mkdir()
    (model / "build.py").write_text(
        """from build123d import Box, Cylinder, Location, Pos\nfrom pydantic import BaseModel\nfrom forge.model import AssemblyInstance, Model, PrintablePart\n\nclass Config(BaseModel):\n    width: float = 10\n    repeat: bool = True\n    rotate: bool = True\n    hole: bool = True\n\ndef build(config):\n    shape = Box(config.width, 6, 4)\n    if config.hole:\n        shape = shape - Pos(2, 0, -1.5) * Cylinder(1, 1.5)\n    instances = [AssemblyInstance("first", Location())]\n    if config.repeat:\n        instances.append(AssemblyInstance("second", Location((18, 0, 0), (0, 0, 90 if config.rotate else 0))))\n    return Model((PrintablePart("body", shape, tuple(instances)),))\n"""
    )

    def snapshot(name, config, camera):
        cfg = tmp_path / f"{name}.yaml"
        cfg.write_text(config)
        result = CliRunner().invoke(
            main,
            [
                "snapshot",
                str(model),
                str(cfg),
                "-o",
                str(tmp_path / name),
                "--camera",
                *camera,
                "--target",
                "0",
                "0",
                "0",
            ],
        )
        assert result.exit_code == 0, result.output
        return Image.open(tmp_path / name / "custom.png").tobytes()

    top = snapshot("top", "{}", ["0", "0", "10"])
    image = Image.open(tmp_path / "top/custom.png")
    assert [image.getpixel(point) != (245, 245, 245) for point in [(100, 400), (200, 280), (675, 280), (570, 400)]] == [
        True,
        False,
        True,
        False,
    ]
    assert top != snapshot("single", "repeat: false", ["0", "0", "10"])
    assert top != snapshot("unrotated", "rotate: false", ["0", "0", "10"])
    assert top != snapshot("wide", "width: 14", ["0", "0", "10"])
    assert top == snapshot("no_hole_top", "hole: false", ["0", "0", "10"])
    assert snapshot("bottom", "{}", ["2", "2", "-10"]) != snapshot("no_hole_bottom", "hole: false", ["2", "2", "-10"])


def test_overwrite_does_not_change_hard_linked_file(tmp_path):
    original = tmp_path / "unrelated.dat"
    original.write_bytes(b"precious data")
    out = tmp_path / "out"
    out.mkdir()
    (out / "custom.png").hardlink_to(original)
    result = CliRunner().invoke(
        main,
        [
            "snapshot",
            str(REFERENCE),
            "-o",
            str(out),
            "--overwrite",
            "--camera",
            "0",
            "0",
            "10",
            "--target",
            "0",
            "0",
            "0",
        ],
    )
    assert result.exit_code == 0, result.output
    assert (original.read_bytes(), Image.open(out / "custom.png").format) == (b"precious data", "PNG")
