import shutil
import subprocess
from pathlib import Path

import pytest
from click.testing import CliRunner
from pydantic import ValidationError
from solid2 import cube, intersection, scad_render, translate

from forge.cli import main
from forge.enclosure import EnclosureConfig, build_box, build_lid, load_config


def config(**changes):
    values = dict(
        width=100,
        depth=80,
        height=30,
        wall_thickness=2,
        floor_thickness=2,
        lid_thickness=2,
        lid_screw_diameter=3,
        lid_pilot_allowance=0.5,
        lid_clearance_allowance=0.3,
        lid_boss_diameter=8,
        lid_pilot_depth=8,
        min_floor_thickness=1,
    )
    return EnclosureConfig(**(values | changes))


def test_builds_separate_parts():
    box, lid = scad_render(build_box(config())), scad_render(build_lid(config()))
    assert "difference()" in box and "difference()" in lid
    assert box != lid


@pytest.mark.parametrize(
    "changes",
    [
        {"width": 0},
        {"height": float("nan")},
        {"lid_pilot_allowance": 3},
        {"lid_pilot_depth": 30},
        {"lid_boss_diameter": 3},
        {"lid_clearance_allowance": 20},
        {
            "mounts": [
                dict(x=50, y=40, screw_diameter=2, height=29, wall_thickness=1, pilot_allowance=0.3, pilot_depth=2)
            ]
        },
        {"mounts": [dict(x=2, y=2, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=2)]},
        {"cutouts": [dict(wall="FRONT", x=50, y=2, width=10, height=5, alignment="CENTER")]},
    ],
)
def test_rejects_invalid_configuration(changes):
    with pytest.raises(ValidationError):
        config(**changes)


def test_loads_example():
    cfg = load_config("config/air_exchanger.yaml")
    assert len(cfg.mounts) == 8
    assert cfg.cutouts == []


@pytest.mark.skipif(not shutil.which("openscad"), reason="OpenSCAD unavailable")
def test_cli_exports_each_part():
    runner = CliRunner()
    for part in ("box", "lid"):
        result = runner.invoke(main, ["enclosure", "config/air_exchanger.yaml", part, "--no-show"])
        assert result.exit_code == 0, result.output
        assert (Path("build") / ("air_exchanger_" + part) / ("air_exchanger_" + part + ".stl")).stat().st_size > 0


def test_cli_reports_invalid_yaml(tmp_path):
    path = tmp_path / "invalid.yaml"
    path.write_text("width: 0\n")
    result = CliRunner().invoke(main, ["enclosure", str(path), "box", "--no-show"])
    assert result.exit_code != 0
    assert "Error:" in result.output


@pytest.mark.parametrize("part", [build_box, build_lid])
@pytest.mark.parametrize("mutation", ["field", "nested", "list"])
def test_build_revalidates_mutated_configuration(part, mutation):
    cfg = config(
        mounts=[dict(x=50, y=40, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=2)]
    )
    if mutation == "field":
        cfg.width = -1
    elif mutation == "nested":
        cfg.mounts[0].pilot_allowance = 3
    else:
        cfg.mounts.append(cfg.mounts[0])
    with pytest.raises(ValidationError):
        part(cfg)


def test_cli_reports_invalid_encoding(tmp_path):
    path = tmp_path / "invalid.yaml"
    path.write_bytes(b"\xff")
    result = CliRunner().invoke(main, ["enclosure", str(path), "box", "--no-show"])
    assert result.exit_code != 0
    assert "Error:" in result.output


@pytest.mark.parametrize("wall,length", [("FRONT", 100), ("BACK", 100), ("LEFT", 80), ("RIGHT", 80)])
@pytest.mark.parametrize("side", ["start", "end"])
def test_cutout_rejects_intrusion_into_perpendicular_wall(wall, length, side):
    x = 1 if side == "start" else length - 3
    cutout = dict(wall=wall, x=x, y=15, width=2, height=4, alignment="LOWER_LEFT")
    with pytest.raises(ValidationError, match="wall edge"):
        config(cutouts=[cutout])


@pytest.mark.skipif(not shutil.which("openscad"), reason="OpenSCAD unavailable")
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
def test_cutout_opening_respects_wall_orientation_and_alignment(tmp_path, wall, alignment, dx, dz):
    c = config(cutouts=[dict(wall=wall, x=40, y=15, width=6, height=4, alignment=alignment)])
    left, bottom = 40 + dx, 15 + dz
    probes = [
        (left + 1, bottom + 1, False),
        (left - 0.2, bottom + 2, True),
        (left + 6.1, bottom + 2, True),
        (left + 3, bottom - 0.2, True),
        (left + 3, bottom + 4.1, True),
    ]
    for index, (horizontal, z, occupied) in enumerate(probes):
        x, y = {
            "FRONT": (horizontal, 1),
            "BACK": (100 - horizontal, 79),
            "LEFT": (1, 80 - horizontal),
            "RIGHT": (99, horizontal),
        }[wall]
        probe = intersection()(build_box(c), translate([x, y, z])(cube([0.05, 0.05, 0.05])))
        source, output = tmp_path / f"probe{index}.scad", tmp_path / f"probe{index}.stl"
        source.write_text(scad_render(probe))
        result = subprocess.run(["openscad", "-o", str(output), str(source)], capture_output=True, text=True)
        assert (result.returncode == 0 and output.exists()) == occupied
        if not occupied:
            assert "empty" in result.stderr.lower()


@pytest.mark.skipif(not shutil.which("openscad"), reason="OpenSCAD unavailable")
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
def test_rendered_fastener_and_mount_sections(tmp_path, part, point, occupied):
    c = config(
        mounts=[dict(x=50, y=40, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.4, pilot_depth=5.5)]
    )
    geometry = build_box(c) if part == "box" else build_lid(c)
    probe = intersection()(geometry, translate(point)(cube([0.1, 0.1, 0.1])))
    source, output = tmp_path / "probe.scad", tmp_path / "probe.stl"
    source.write_text("$fn=64;\n" + scad_render(probe))
    result = subprocess.run(["openscad", "-o", str(output), str(source)], capture_output=True, text=True)
    assert (result.returncode == 0 and output.exists()) == occupied
    if not occupied:
        assert "empty" in result.stderr.lower()


def test_multiple_features_enforce_clearance_boundaries():
    mount = dict(x=50, y=40, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=2)
    other = mount | {"x": 54.011}
    cuts = [
        dict(wall="FRONT", x=35, y=12, width=5, height=5, alignment="LOWER_LEFT"),
        dict(wall="FRONT", x=40.011, y=12, width=5, height=5, alignment="LOWER_LEFT"),
    ]
    config(mounts=[mount, other], cutouts=cuts)
    with pytest.raises(ValidationError, match="overlap"):
        config(mounts=[mount, other | {"x": 54}], cutouts=cuts)
    with pytest.raises(ValidationError, match="overlap"):
        config(mounts=[mount, other], cutouts=[cuts[0], cuts[1] | {"x": 40}])
