from click.testing import CliRunner

from forge.cli import main


def test_enclosure_config_exports_both_parts(tmp_path):
    result = CliRunner().invoke(main, ["build", "enclosure", "projects/air-exchanger/config.yaml", "-o", str(tmp_path)])
    assert result.exit_code == 0, result.output
    assert sorted(path.name for path in tmp_path.glob("*.stl")) == ["box.stl", "lid.stl"]
    assert all(path.stat().st_size > 0 for path in tmp_path.glob("*.stl"))


def test_enclosure_config_rejects_invalid_yaml(tmp_path):
    path = tmp_path / "invalid.yaml"
    path.write_text("height: 0\n")
    result = CliRunner().invoke(main, ["build", "enclosure", str(path), "-o", str(tmp_path / "out")])
    assert result.exit_code != 0
    assert "Error:" in result.output


def test_enclosure_config_rejects_invalid_encoding(tmp_path):
    path = tmp_path / "invalid.yaml"
    path.write_bytes(b"\xff")
    result = CliRunner().invoke(main, ["build", "enclosure", str(path), "-o", str(tmp_path / "out")])
    assert result.exit_code != 0
    assert "Error:" in result.output
