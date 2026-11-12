from pathlib import Path

from click.testing import CliRunner

from forge.cli import main


class TestEnclosureCli:
    def test_cli_exports_each_part(self):
        runner = CliRunner()
        for part in ("box", "lid"):
            result = runner.invoke(main, ["enclosure", "config/air_exchanger.yaml", part, "--no-show"])
            assert result.exit_code == 0, result.output
            assert (Path("build") / ("air_exchanger_" + part) / ("air_exchanger_" + part + ".stl")).stat().st_size > 0

    def test_cli_reports_invalid_yaml(self, tmp_path):
        path = tmp_path / "invalid.yaml"
        path.write_text("width: 0\n")
        result = CliRunner().invoke(main, ["enclosure", str(path), "box", "--no-show"])
        assert result.exit_code != 0
        assert "Error:" in result.output

    def test_cli_reports_invalid_encoding(self, tmp_path):
        path = tmp_path / "invalid.yaml"
        path.write_bytes(b"\xff")
        result = CliRunner().invoke(main, ["enclosure", str(path), "box", "--no-show"])
        assert result.exit_code != 0
        assert "Error:" in result.output

    def test_cli_out_dir_renders_into_new_nested_directory(self, tmp_path):
        out_dir = tmp_path / "nested" / "out"
        for part in ("box", "lid"):
            result = CliRunner().invoke(
                main, ["enclosure", "config/air_exchanger.yaml", part, "--no-show", "--out-dir", str(out_dir)]
            )
            assert result.exit_code == 0, result.output
            name = "air_exchanger_" + part
            assert (out_dir / (name + ".scad")).stat().st_size > 0
            assert (out_dir / (name + ".stl")).stat().st_size > 0

    def test_cli_out_dir_rejects_existing_file(self, tmp_path):
        out_file = tmp_path / "occupied"
        out_file.write_bytes(b"x")
        result = CliRunner().invoke(
            main, ["enclosure", "config/air_exchanger.yaml", "box", "--no-show", "--out-dir", str(out_file)]
        )
        assert result.exit_code != 0
        assert "Error" in result.output

    def test_cli_out_dir_nested_under_existing_file_reports_click_error(self, tmp_path):
        out_file = tmp_path / "occupied"
        out_file.write_bytes(b"x")
        result = CliRunner().invoke(
            main, ["enclosure", "config/air_exchanger.yaml", "box", "--no-show", "--out-dir", str(out_file / "out")]
        )
        assert result.exit_code != 0
        assert "Error:" in result.output

    def test_cli_reports_missing_openscad_as_rendering_failure(self, tmp_path):
        empty_path = tmp_path / "empty-path"
        empty_path.mkdir()
        out_dir = tmp_path / "out"
        runner = CliRunner(env={"PATH": str(empty_path)})
        result = runner.invoke(
            main, ["enclosure", "config/air_exchanger.yaml", "box", "--no-show", "--out-dir", str(out_dir)]
        )
        assert result.exit_code != 0
        assert "Rendering failed" in result.output
        assert "openscad" in result.output
        assert "Cannot write output files" not in result.output
