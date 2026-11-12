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
