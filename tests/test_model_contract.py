from pathlib import Path

import pytest
from build123d import Box, Location, Part, Pos, Rot, export_stl
from click.testing import CliRunner

from forge.build import main
from forge.model import AssemblyInstance, Model, PrintablePart, load_config
from forge.models.window_controller.bracket import build_bracket_assembly
from forge.models.window_controller.build import Config, build
from forge.models.window_controller.foot import build_foot_assembly
from forge.models.window_controller.panel import build_panel
from tests.models.reference_cases import REFERENCES
from tests.models.stl_equal import assert_stl_equal


def test_window_model_has_five_printable_parts_and_six_instances():
    model = build(Config())
    assert [(p.name, [i.name for i in p.instances]) for p in model.parts] == [
        ("housing", ["housing"]),
        ("panel", ["panel"]),
        ("bracket", ["bracket"]),
        ("foot", ["left_foot", "right_foot"]),
        ("coupling", ["coupling"]),
    ]
    assert all(p.shape.is_valid and p.shape.solids() for p in model.parts)


def test_print_parts_match_references_and_assembly_locations(tmp_path):
    config = Config()
    model = build(config)
    for part in model.parts:
        output = tmp_path / f"{part.name}.stl"
        export_stl(part.shape, output, tolerance=0.01, angular_tolerance=0.1)
        assert_stl_equal(output, REFERENCES / f"window_{part.name}.stl")
    bracket, foot = model.parts[2:4]
    expected = [
        build_bracket_assembly(config),
        *[Pos(x, 0, 0) * build_foot_assembly(config) for x in config.restraint_arm_centers],
    ]
    actual = [bracket.instances[0].location * bracket.shape, *[i.location * foot.shape for i in foot.instances]]
    for a, b in zip(actual, expected, strict=True):
        assert (a - b).volume == pytest.approx(0, abs=1e-6)
        assert (b - a).volume == pytest.approx(0, abs=1e-6)


def test_varied_shelf_positions_build():
    project = Path(__file__).resolve().parents[1] / "projects/window-controller"
    for position in (42.5, 40):
        config = load_config(project / f"shelf-{position}.yaml", Config)
        assert config.panel.shelf_position == position
        assert len(build(config).parts) == 5


def test_varied_contract_coupling_reference_and_assembly_placement(tmp_path):
    config = Config(panel={"shelf_position": 40}, coupling={"motor_clearance": 0.4})
    model = build(config)
    panel = next(part for part in model.parts if part.name == "panel")
    coupling = next(part for part in model.parts if part.name == "coupling")
    output = tmp_path / "coupling.stl"
    export_stl(coupling.shape, output, tolerance=0.01, angular_tolerance=0.1)
    assert_stl_equal(output, REFERENCES / "window_coupling_clearance.stl")
    expected = Pos(0, 0, config.housing.height) * Rot(-config.housing.angle, 0, 0) * build_panel(config)
    actual = panel.instances[0].location * panel.shape
    assert (actual - expected).volume == pytest.approx(0, abs=1e-6)
    assert (expected - actual).volume == pytest.approx(0, abs=1e-6)
    expected_coupling = (
        Pos(0, 0, config.housing.height)
        * Rot(-config.housing.angle, 0, 0)
        * Pos(config.panel.shaft_x, 40 + config.panel.shelf_thickness / 2, config.panel.shaft_height)
        * Rot(-90, 0, 0)
        * coupling.shape
    )
    actual_coupling = coupling.instances[0].location * coupling.shape
    assert (actual_coupling - expected_coupling).volume == pytest.approx(0, abs=1e-6)
    assert (expected_coupling - actual_coupling).volume == pytest.approx(0, abs=1e-6)


def test_viewer_reports_invalid_config(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("panel: {shelf_position: -1}")
    result = CliRunner().invoke(main, ["--send", "1234", "window_controller", str(path)])
    assert result.exit_code == 1
    assert "shelf_position" in result.output


def test_rejects_duplicate_names_and_empty_shapes():
    instance = AssemblyInstance("one", Location())
    part = PrintablePart("part", Box(1, 1, 1), (instance,))
    with pytest.raises(ValueError, match="part"):
        Model((part, part))
    with pytest.raises(ValueError, match="instance"):
        Model((part, PrintablePart("other", Box(1, 1, 1), (instance,))))
    with pytest.raises(ValueError, match="empty|valid"):
        PrintablePart("empty", Part(), (instance,))


@pytest.mark.parametrize("name", ["", 1, None])
def test_rejects_invalid_names(name):
    with pytest.raises(ValueError, match="name"):
        AssemblyInstance(name, Location())
    with pytest.raises(ValueError, match="name"):
        PrintablePart(name, Box(1, 1, 1), (AssemblyInstance("one", Location()),))


def test_rejects_invalid_instance_and_part_entries():
    with pytest.raises(ValueError, match="instance"):
        PrintablePart("part", Box(1, 1, 1), ("bad",))
    with pytest.raises(ValueError, match="part"):
        Model(("bad",))
    with pytest.raises(ValueError, match="instance"):
        PrintablePart("part", Box(1, 1, 1), None)
    with pytest.raises(ValueError, match="part"):
        Model(None)
    with pytest.raises(ValueError, match="Location"):
        AssemblyInstance("one", "bad")


@pytest.mark.parametrize(
    "content",
    [
        "panel: {}\npanel: {}\n",
        "panel:\n  shelf_position: 40\n  shelf_position: 42.5\n",
        "unknown: [{nested: 1, nested: 2}]\n",
        "panel: {<<: &defaults {shelf_position: 40}, shelf_position: 42.5}\n",
    ],
)
def test_rejects_duplicate_yaml_keys_at_any_depth(tmp_path, content):
    path = tmp_path / "duplicate.yaml"
    path.write_text(content)
    with pytest.raises(ValueError, match="duplicate"):
        load_config(path, Config)


def test_yaml_config_and_errors(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("panel:\n  shelf_position: 40\n")
    assert load_config(path, Config).panel.shelf_position == 40
    for content, error in [("[]", "mapping"), ("panel: [", "YAML"), ("panel: {shelf_position: -1}", "shelf_position")]:
        path.write_text(content)
        with pytest.raises(ValueError, match=error):
            load_config(path, Config)
