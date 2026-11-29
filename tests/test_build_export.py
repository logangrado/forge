import os
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest
from build123d import Box, export_stl
from click.testing import CliRunner

from forge.cli import main
from tests.models.reference_cases import REFERENCES
from tests.models.stl_equal import assert_stl_equal


def test_build_exports_selected_part_and_preserves_unrelated_file(tmp_path):
    (tmp_path / "notes.txt").write_text("keep")
    result = CliRunner().invoke(main, ["build", "window_controller", "--part", "foot", "-o", str(tmp_path)])
    assert (result.exit_code, sorted(p.name for p in tmp_path.glob("*.stl")), (tmp_path / "notes.txt").read_text()) == (
        0,
        ["foot.stl"],
        "keep",
    )


def test_build_rejects_unrelated_existing_stl(tmp_path):
    target = tmp_path / "foot.stl"
    target.write_text("unrelated")
    result = CliRunner().invoke(main, ["build", "window_controller", "--part", "foot", "-o", str(tmp_path)])
    assert (result.exit_code != 0, target.read_text()) == (True, "unrelated")


def test_unknown_part_does_not_change_previous_outputs(tmp_path):
    runner = CliRunner()
    assert runner.invoke(main, ["build", "window_controller", "--part", "foot", "-o", str(tmp_path)]).exit_code == 0
    before = (tmp_path / "foot.stl").read_bytes()
    result = runner.invoke(main, ["build", "window_controller", "--part", "unknown", "-o", str(tmp_path)])
    assert (result.exit_code != 0, (tmp_path / "foot.stl").read_bytes() == before) == (True, True)


def test_invalid_configuration_retains_previous_output(tmp_path):
    runner = CliRunner()
    args = ["build", "window_controller", "--part", "foot", "-o", str(tmp_path / "out")]
    assert runner.invoke(main, args).exit_code == 0
    target = tmp_path / "out" / "foot.stl"
    before = target.read_bytes()
    config = tmp_path / "bad.yaml"
    config.write_text("coupling: [invalid]\n")
    result = runner.invoke(main, args + [str(config)])
    assert (result.exit_code != 0, target.read_bytes() == before) == (True, True)


def test_rejects_traversal_in_part_name(tmp_path):
    model = tmp_path / "model"
    model.mkdir()
    (model / "build.py").write_text("""from pydantic import BaseModel
from build123d import Box, Location, Part
from forge.model import Model, PrintablePart, AssemblyInstance
class Config(BaseModel): pass
def build(config):
    return Model((PrintablePart("../escape", Part(Box(1, 1, 1)), (AssemblyInstance("one", Location()),)),))
""")
    result = CliRunner().invoke(main, ["build", str(model), "-o", str(tmp_path / "out")])
    assert (result.exit_code != 0, (tmp_path / "escape.stl").exists()) == (True, False)


def test_default_output_contains_each_printable_part_once_and_matches_reference(tmp_path):
    runner = CliRunner()
    with runner.isolated_filesystem(temp_dir=tmp_path):
        result = runner.invoke(main, ["build", "window_controller"])
        directory = Path("build/window_controller/default")
        assert (result.exit_code, sorted(p.name for p in directory.glob("*.stl"))) == (
            0,
            ["bracket.stl", "coupling.stl", "foot.stl", "housing.stl", "panel.stl"],
        )
        assert_stl_equal(directory / "foot.stl", REFERENCES / "window_foot.stl")
        assert "foot.stl" in result.output


def test_yaml_variant_default_directory_matches_reference(tmp_path):
    runner = CliRunner()
    with runner.isolated_filesystem(temp_dir=tmp_path):
        Path("variant.yaml").write_text("coupling:\n  motor_clearance: 0.4\n")
        result = runner.invoke(main, ["build", "window_controller", "variant.yaml", "--part", "coupling"])
        directory = Path("build/window_controller/variant")
        assert (result.exit_code, sorted(p.name for p in directory.glob("*.stl"))) == (0, ["coupling.stl"])
        assert_stl_equal(directory / "coupling.stl", REFERENCES / "window_coupling_clearance.stl")


@pytest.mark.parametrize("alias", ["--out-dir", "--out", "-o"])
def test_output_aliases_export_selected_part_against_reference(alias, tmp_path):
    result = CliRunner().invoke(main, ["build", "window_controller", "--part", "coupling", alias, str(tmp_path)])
    assert (result.exit_code, sorted(p.name for p in tmp_path.glob("*.stl"))) == (0, ["coupling.stl"])
    assert_stl_equal(tmp_path / "coupling.stl", REFERENCES / "window_coupling.stl")


def test_staging_failure_on_later_unrelated_target_keeps_previous_outputs(tmp_path):
    runner = CliRunner()
    args = ["build", "window_controller", "-o", str(tmp_path)]
    assert runner.invoke(main, args + ["--part", "housing"]).exit_code == 0
    housing = tmp_path / "housing.stl"
    previous = housing.read_bytes()
    manifest = (tmp_path / ".forge-outputs.json").read_bytes()
    (tmp_path / "panel.stl").write_text("unrelated")
    result = runner.invoke(main, args)
    assert (
        result.exit_code != 0,
        housing.read_bytes() == previous,
        (tmp_path / "panel.stl").read_text(),
        (tmp_path / ".forge-outputs.json").read_bytes() == manifest,
        sorted(p.name for p in tmp_path.glob("*.stl")),
    ) == (True, True, "unrelated", True, ["housing.stl", "panel.stl"])


def test_refuses_unrelated_manifest_without_modifying_it(tmp_path):
    manifest = tmp_path / ".forge-outputs.json"
    manifest.write_text("{}")
    result = CliRunner().invoke(main, ["build", "window_controller", "--part", "foot", "-o", str(tmp_path)])
    assert (result.exit_code != 0, manifest.read_text(), list(tmp_path.glob("*.stl"))) == (True, "{}", [])


def test_watch_rebuilds_and_only_shows_successful_exports_over_websocket(tmp_path):
    model = tmp_path / "model"
    model.mkdir()
    config = tmp_path / "config.yaml"
    config.write_text("size: 2\n")
    out = tmp_path / "output"
    messages = tmp_path / "messages"
    browser_pid = tmp_path / "browser.pid"
    reconnect = tmp_path / "reconnect"
    counter = tmp_path / "build-count"
    browser = tmp_path / "browser.py"
    browser.write_text(f"""#!{sys.executable}
import os, sys, time
from pathlib import Path
from websockets.sync.client import connect
Path({str(browser_pid)!r}).write_text(str(os.getpid()))
url = sys.argv[1].replace("http:", "ws:")
while True:
    with connect(url, max_size=None) as ws:
        ws.send("L:")
        while True:
            if Path({str(reconnect)!r}).exists():
                Path({str(reconnect)!r}).unlink()
                break
            try:
                message = ws.recv(timeout=0.2)
            except TimeoutError:
                continue
            with Path({str(messages)!r}).open("a") as stream:
                stream.write(str(message) + "\\n")
    time.sleep(1.5)
""")
    browser.chmod(0o755)

    def source(version):
        return f'''from pathlib import Path
from pydantic import BaseModel
from build123d import Box, Location, Part, Pos
from forge.model import Model, PrintablePart, AssemblyInstance
class Config(BaseModel):
    size: float = 1
class BrokenLocation(Location):
    def __mul__(self, other): raise RuntimeError("broken placement")
def build(config):
    counter = Path({str(counter)!r})
    with counter.open("a") as stream: stream.write("build\\n")
    return Model((
        PrintablePart("cube", Part(Box(config.size, config.size, config.size)), (AssemblyInstance("{version}_" + str(config.size), BrokenLocation() if config.size == 5 else Location()), AssemblyInstance("second", Pos(5, 0, 0)))),
        PrintablePart("other", Part(Box(1, 1, 1)), (AssemblyInstance("other", Location()),)),
    ))
'''

    (model / "build.py").write_text(source("first"))
    env = os.environ.copy()
    env["BROWSER"] = f"{browser} %s &"
    log = tmp_path / "watch.log"

    def wait_for(predicate, description, timeout=30):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate():
                return
            if process.poll() is not None:
                break
            time.sleep(0.1)
        raise AssertionError(f"Timed out waiting for {description}: {log.read_text()}")

    def seen(value):
        return messages.exists() and value in messages.read_text()

    with log.open("w") as stream:
        process = subprocess.Popen(
            [sys.executable, "-m", "forge.cli", "build", str(model), str(config), "-w", "-o", str(out)],
            env=env,
            stdout=stream,
            stderr=subprocess.STDOUT,
        )
        try:
            wait_for(lambda: seen("first_2.0") and (out / "other.stl").exists(), "initial preview and export")
            time.sleep(2)
            before = len(counter.read_text().splitlines())
            time.sleep(2)
            assert (before, len(counter.read_text().splitlines())) == (1, 1)
            initial = (out / "cube.stl").read_bytes()
            config.write_text("size: 3\n")
            wait_for(lambda: seen("first_3.0") and (out / "cube.stl").read_bytes() != initial, "configuration rebuild")
            expected = tmp_path / "expected.stl"
            export_stl(Box(3, 3, 3), expected, tolerance=0.01, angular_tolerance=0.1)
            assert_stl_equal(out / "cube.stl", expected)
            assert len(counter.read_text().splitlines()) == 2
            previous = (out / "cube.stl").read_bytes()
            (out / "other.stl").write_text("unrelated")
            config.write_text("size: 4\n")
            wait_for(lambda: "Refusing to overwrite" in log.read_text(), "failed export")
            time.sleep(1)
            assert (
                seen("first_4.0"),
                (out / "cube.stl").read_bytes() == previous,
                len(counter.read_text().splitlines()),
            ) == (False, True, 3)
            (out / "other.stl").unlink()
            (model / "build.py").write_text(source("changed"))
            wait_for(lambda: seen("changed_4.0"), "source rebuild")
            assert len(counter.read_text().splitlines()) == 4
            reconnect.write_text("reconnect")
            wait_for(lambda: not reconnect.exists(), "disconnect")
            wait_for(lambda: len(counter.read_text().splitlines()) >= 5, "reconnect rebuild")
            assert len(counter.read_text().splitlines()) == 5
            previous = (out / "cube.stl").read_bytes()
            log_offset = len(log.read_text())
            config.write_text("size: 5\n")
            wait_for(lambda: "Preview failed after STL export" in log.read_text(), "preview failure")
            assert (
                seen("changed_5.0"),
                (out / "cube.stl").read_bytes() != previous,
                "Build failed for" in log.read_text()[log_offset:],
            ) == (False, True, False)
            reconnect.write_text("reconnect")
            wait_for(lambda: not reconnect.exists(), "second disconnect")
            config.write_text("size: 6\n")
            wait_for(lambda: seen("changed_6.0"), "preview recovery after reconnect")
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
            if browser_pid.exists():
                try:
                    os.kill(int(browser_pid.read_text()), 15)
                except ProcessLookupError:
                    pass


def test_rejects_symlink_manifest_without_modifying_target(tmp_path):
    target = tmp_path / "notes.json"
    target.write_text("{}")
    (tmp_path / ".forge-outputs.json").symlink_to(target)
    result = CliRunner().invoke(main, ["build", "window_controller", "--part", "foot", "-o", str(tmp_path)])
    assert (result.exit_code != 0, target.read_text(), list(tmp_path.glob("*.stl"))) == (True, "{}", [])


def test_preview_failure_reports_exported_paths(tmp_path):
    model = tmp_path / "model"
    model.mkdir()
    (model / "build.py").write_text("""from pydantic import BaseModel
from build123d import Box, Location, Part
from forge.model import Model, PrintablePart, AssemblyInstance
class Config(BaseModel): pass
class BrokenLocation(Location):
    def __mul__(self, other): raise RuntimeError("broken placement")
def build(config):
    return Model((PrintablePart("cube", Part(Box(1, 1, 1)), (AssemblyInstance("cube", BrokenLocation()),)),))
""")
    out = tmp_path / "out"
    result = CliRunner().invoke(main, ["build", str(model), "--out", str(out), "--send", "1234"])
    assert (
        result.exit_code != 0,
        "Preview failed" in result.output,
        "Build failed" in result.output,
        str(out / "cube.stl") in result.output,
        (out / "cube.stl").exists(),
    ) == (True, True, False, True, True)


def test_publish_failure_restores_previous_files_and_modes_and_removes_new_outputs(tmp_path):
    if sys.platform != "linux":
        pytest.skip("bind-mount failure test requires Linux user and mount namespaces")
    if not shutil.which("unshare") or not shutil.which("mount"):
        pytest.skip("unshare and mount are required")
    probe = subprocess.run(["unshare", "-Urnm", "true"], capture_output=True, text=True)
    if probe.returncode:
        pytest.skip(f"user and mount namespaces unavailable: {probe.stderr.strip()}")
    model = tmp_path / "model"
    model.mkdir()
    (model / "build.py").write_text("""from pydantic import BaseModel
from build123d import Box, Location, Part
from forge.model import Model, PrintablePart, AssemblyInstance
class Config(BaseModel):
    size: float = 1
def build(config):
    return Model(tuple(PrintablePart(name, Part(Box(config.size, 1, 1)),
        (AssemblyInstance(name, Location()),)) for name in ("first", "second", "new", "last")))
""")
    out = tmp_path / "out"
    args = ["build", str(model), "-o", str(out)]
    runner = CliRunner()
    assert runner.invoke(main, args + ["--part", "first"]).exit_code == 0
    assert runner.invoke(main, args + ["--part", "second"]).exit_code == 0
    assert runner.invoke(main, args + ["--part", "last"]).exit_code == 0
    first, second, last, manifest = (
        out / name for name in ("first.stl", "second.stl", "last.stl", ".forge-outputs.json")
    )
    first.chmod(0o640)
    second.chmod(0o600)
    last.chmod(0o604)
    before = [p.read_bytes() for p in (first, second, last, manifest)]
    config = tmp_path / "variant.yaml"
    config.write_text("size: 2\n")
    script = """import subprocess, sys
mount = subprocess.run(["mount", "--bind", sys.argv[1], sys.argv[1]], capture_output=True, text=True)
if mount.returncode:
    print("MOUNT_UNAVAILABLE:", mount.stderr)
    sys.exit(77)
result = subprocess.run([sys.executable, "-m", "forge.cli", "build", sys.argv[2], sys.argv[3], "-o", sys.argv[4]], capture_output=True, text=True)
print(result.stdout, result.stderr)
sys.exit(result.returncode)
"""
    result = subprocess.run(
        ["unshare", "-Urnm", sys.executable, "-c", script, str(last), str(model), str(config), str(out)],
        capture_output=True,
        text=True,
        timeout=40,
    )
    if result.returncode == 77:
        pytest.skip(result.stdout)
    assert (
        result.returncode != 0,
        "resource busy" in result.stdout.lower(),
        [p.read_bytes() for p in (first, second, last, manifest)] == before,
        [stat.S_IMODE(p.stat().st_mode) for p in (first, second, last)],
        (out / "new.stl").exists(),
    ) == (True, True, True, [0o640, 0o600, 0o604], False)
