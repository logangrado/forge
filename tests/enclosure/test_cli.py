import shutil
from pathlib import Path
from uuid import uuid4

from click.testing import CliRunner

from forge.cli import main


class TestEnclosureCli:
    def test_cli_exports_both_parts_to_default_directory(self, tmp_path):
        config = tmp_path / f"enclosure_{uuid4().hex}.yaml"
        shutil.copyfile("config/air_exchanger.yaml", config)
        out_dir = Path(__file__).resolve().parents[2] / "build" / config.stem
        try:
            result = CliRunner().invoke(main, ["enclosure", str(config), "--no-show", "--fn", "12"])
            assert result.exit_code == 0, result.output
            for part in ("box", "lid"):
                name = config.stem + "_" + part
                assert (out_dir / (name + ".stl")).stat().st_size > 0
                assert "$fn = 12;" in (out_dir / (name + ".scad")).read_text()
                assert str(out_dir / (name + ".stl")) in result.output
        finally:
            shutil.rmtree(out_dir, ignore_errors=True)

    def test_cli_rejects_old_part_argument(self):
        result = CliRunner().invoke(main, ["enclosure", "config/air_exchanger.yaml", "box", "--no-show"])
        assert result.exit_code != 0
        assert "unexpected extra argument" in result.output

    def test_cli_reports_invalid_yaml(self, tmp_path):
        path = tmp_path / "invalid.yaml"
        path.write_text("width: 0\n")
        result = CliRunner().invoke(main, ["enclosure", str(path), "--no-show"])
        assert result.exit_code != 0
        assert "Error:" in result.output

    def test_cli_reports_invalid_encoding(self, tmp_path):
        path = tmp_path / "invalid.yaml"
        path.write_bytes(b"\xff")
        result = CliRunner().invoke(main, ["enclosure", str(path), "--no-show"])
        assert result.exit_code != 0
        assert "Error:" in result.output

    def test_cli_out_dir_renders_into_new_nested_directory(self, tmp_path):
        out_dir = tmp_path / "nested" / "out"
        result = CliRunner().invoke(
            main, ["enclosure", "config/air_exchanger.yaml", "--no-show", "--out-dir", str(out_dir)]
        )
        assert result.exit_code == 0, result.output
        for part in ("box", "lid"):
            name = "air_exchanger_" + part
            assert (out_dir / (name + ".scad")).stat().st_size > 0
            assert (out_dir / (name + ".stl")).stat().st_size > 0
            assert str(out_dir / (name + ".stl")) in result.output

    def test_cli_out_dir_rejects_existing_file(self, tmp_path):
        out_file = tmp_path / "occupied"
        out_file.write_bytes(b"x")
        result = CliRunner().invoke(
            main, ["enclosure", "config/air_exchanger.yaml", "--no-show", "--out-dir", str(out_file)]
        )
        assert result.exit_code != 0
        assert "Error" in result.output

    def test_cli_out_dir_nested_under_existing_file_reports_click_error(self, tmp_path):
        out_file = tmp_path / "occupied"
        out_file.write_bytes(b"x")
        result = CliRunner().invoke(
            main, ["enclosure", "config/air_exchanger.yaml", "--no-show", "--out-dir", str(out_file / "out")]
        )
        assert result.exit_code != 0
        assert "Error:" in result.output

    def test_cli_reports_missing_openscad_as_rendering_failure(self, tmp_path):
        empty_path = tmp_path / "empty-path"
        empty_path.mkdir()
        out_dir = tmp_path / "out"
        runner = CliRunner(env={"PATH": str(empty_path)})
        result = runner.invoke(main, ["enclosure", "config/air_exchanger.yaml", "--no-show", "--out-dir", str(out_dir)])
        assert result.exit_code != 0
        assert "Rendering failed" in result.output
        assert "openscad" in result.output
        assert "Cannot write output files" not in result.output

    def test_cli_propagates_openscad_failure_output(self, tmp_path):
        executable = tmp_path / "openscad"
        executable.write_text("#!/bin/sh\necho deliberate-failure >&2\nexit 1\n")
        executable.chmod(0o755)
        result = CliRunner(env={"PATH": str(tmp_path)}).invoke(
            main, ["enclosure", "config/air_exchanger.yaml", "--no-show", "--out-dir", str(tmp_path / "out")]
        )
        assert result.exit_code != 0
        assert "Error:" in result.output
        assert "deliberate-failure" in result.output

    def test_cli_reports_box_failure_after_lid_export_without_viewer(self, tmp_path):
        executable = tmp_path / "openscad"
        executable.write_text(
            '#!/bin/sh\ncase "$2" in\n  *_lid.stl) printf lid > "$2" ;;\n  *) echo box-failure >&2; exit 1 ;;\nesac\n'
        )
        executable.chmod(0o755)
        viewer_marker = tmp_path / "viewer-launched"
        pkill = tmp_path / "pkill"
        pkill.write_text(f"#!/bin/sh\nprintf launched > '{viewer_marker}'\n")
        pkill.chmod(0o755)
        out_dir = tmp_path / "out"
        result = CliRunner(env={"PATH": str(tmp_path)}).invoke(
            main, ["enclosure", "config/air_exchanger.yaml", "--out-dir", str(out_dir)]
        )
        assert result.exit_code != 0
        assert "Error:" in result.output
        assert "box-failure" in result.output
        assert (out_dir / "air_exchanger_lid.stl").read_text() == "lid"
        assert not viewer_marker.exists()
