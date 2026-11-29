import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.request import urlopen

from click.testing import CliRunner
from websockets.sync.client import connect

from forge.build import main


def test_builds_named_part(monkeypatch):
    shown = []
    monkeypatch.setattr(
        "forge.build.show", lambda *shapes, names, port, **options: shown.append((len(shapes), names, port, options))
    )
    result = CliRunner().invoke(main, ["--send", "1234", "window_controller"])
    assert (result.exit_code, shown) == (
        0,
        [
            (
                6,
                ["housing", "panel", "bracket", "left_foot", "right_foot", "coupling"],
                1234,
                {"orbit_control": True, "cursor_pivot": False},
            )
        ],
    )


def test_accepts_relative_path(monkeypatch):
    shown = []
    monkeypatch.setattr(
        "forge.build.show", lambda *shapes, names, port, **options: shown.append((len(shapes), names, port, options))
    )
    result = CliRunner().invoke(main, ["--send", "1234", "src/forge/models/window_controller"])
    assert (result.exit_code, shown) == (
        0,
        [
            (
                6,
                ["housing", "panel", "bracket", "left_foot", "right_foot", "coupling"],
                1234,
                {"orbit_control": True, "cursor_pivot": False},
            )
        ],
    )


def test_accepts_relative_path_with_trailing_slash(monkeypatch):
    shown = []
    monkeypatch.setattr(
        "forge.build.show", lambda *shapes, names, port, **options: shown.append((len(shapes), names, port, options))
    )
    result = CliRunner().invoke(main, ["--send", "1234", "src/forge/models/window_controller/"])
    assert (result.exit_code, shown) == (
        0,
        [
            (
                6,
                ["housing", "panel", "bracket", "left_foot", "right_foot", "coupling"],
                1234,
                {"orbit_control": True, "cursor_pivot": False},
            )
        ],
    )


def test_rejects_unknown_part():
    result = CliRunner().invoke(main, ["unknown"])
    assert result.exit_code != 0
    assert "unknown" in result.output


def test_rejects_invalid_path():
    result = CliRunner().invoke(main, ["src/forge/nope"])
    assert result.exit_code != 0
    assert "nope" in result.output


def test_missing_part_is_required():
    result = CliRunner().invoke(main, [])
    assert result.exit_code != 0
    assert "missing argument" in result.output.lower()


def test_watch_rebuilds_after_failure_and_change(monkeypatch, tmp_path):
    calls = []
    watched = []
    (tmp_path / "build.py").write_text("")

    class Viewer:
        browser = object()

    @contextmanager
    def viewer():
        yield Viewer(), 1234

    def run(command, check):
        calls.append(command)
        if len(calls) == 1:
            raise RuntimeError("broken build")

    monkeypatch.setattr("forge.build.viewer", viewer)
    monkeypatch.setattr("forge.build.subprocess.run", run)

    def changes(*args, **kwargs):
        watched.extend(args)
        return iter([{("modified", str(tmp_path / "build.py"))}])

    monkeypatch.setattr("forge.build.watch", changes)
    result = CliRunner().invoke(main, ["-w", str(tmp_path)])
    assert (result.exit_code, len(calls), "broken build" in result.output, tmp_path in watched) == (0, 2, True, True)


def test_watch_child_uses_canonical_path(monkeypatch):
    calls = []

    class Viewer:
        browser = object()

    @contextmanager
    def viewer():
        yield Viewer(), 1234

    monkeypatch.setattr("forge.build.viewer", viewer)
    monkeypatch.setattr("forge.build.subprocess.run", lambda command, check: calls.append(command))
    monkeypatch.setattr("forge.build.watch", lambda *args, **kwargs: iter([]))
    result = CliRunner().invoke(main, ["-w", "src/forge/models/window_controller/"])
    assert (result.exit_code, [command[1:] for command in calls]) == (
        0,
        [["-m", "forge.build", "--send", "1234", str(Path("src/forge/models/window_controller").resolve())]],
    )


def test_starts_browser_and_delivers_cube_over_real_transport(monkeypatch):
    received = []
    threads = []

    def open_browser(url):
        with urlopen(url, timeout=5) as response:
            assert response.status == 200
            assert b"<html" in response.read().lower()

        def browser():
            time.sleep(0.3)
            with connect(url.replace("http:", "ws:"), max_size=None) as ws:
                ws.send("L:")
                while True:
                    message = ws.recv(timeout=15)
                    received.append(message)
                    if "housing" in message and "panel" in message:
                        return

        thread = threading.Thread(target=browser)
        thread.start()
        threads.append(thread)
        return True

    monkeypatch.setattr("forge.build.webbrowser.open", open_browser)
    monkeypatch.setattr("forge.build.wait_for_close", lambda: threads[0].join(timeout=20))
    result = CliRunner().invoke(main, ["window_controller"])
    for thread in threads:
        thread.join(timeout=20)
    assert (result.exit_code, any("housing" in msg and "panel" in msg for msg in received)) == (0, True)


def test_browser_open_failure_is_reported(monkeypatch):
    monkeypatch.setattr("forge.build.webbrowser.open", lambda url: False)
    result = CliRunner().invoke(main, ["window_controller"])
    assert result.exit_code != 0
    assert "browser" in result.output.lower()


def test_watch_rebuilds_when_browser_reconnects(monkeypatch):
    calls = []

    class Viewer:
        browser = object()

    state = Viewer()

    @contextmanager
    def viewer():
        yield state, 1234

    def changes(*args, **kwargs):
        state.browser = None
        yield set()
        state.browser = object()
        yield set()

    monkeypatch.setattr("forge.build.viewer", viewer)
    monkeypatch.setattr("forge.build.subprocess.run", lambda command, check: calls.append(command))
    monkeypatch.setattr("forge.build.watch", changes)
    result = CliRunner().invoke(main, ["-w", "window_controller"])
    assert (result.exit_code, len(calls)) == (0, 2)


def test_rejects_directory_without_build_file(tmp_path):
    result = CliRunner().invoke(main, [str(tmp_path)])
    assert result.exit_code != 0
    assert "build.py" in result.output


def test_rejects_file_instead_of_directory(tmp_path):
    path = tmp_path / "file"
    path.write_text("")
    result = CliRunner().invoke(main, [str(path)])
    assert result.exit_code != 0
    assert "directory" in result.output.lower()


def test_reports_model_build_errors(tmp_path):
    (tmp_path / "build.py").write_text("def build(): raise ValueError('bad dimensions')\nPART_NAMES = ()\n")
    result = CliRunner().invoke(main, ["--send", "1234", str(tmp_path)])
    assert (result.exit_code, "Build failed" in result.output, "bad dimensions" in result.output) == (1, True, True)


def test_missing_bare_path_with_trailing_slash_does_not_fall_back_to_model(tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "forge.build", "--send", "1234", "window_controller/"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert (result.returncode, str(tmp_path / "window_controller") in result.stderr) == (2, True)
