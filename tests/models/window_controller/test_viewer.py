import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from ocp_viewer.server import create_server
from websockets.sync.client import connect

import forge.build


def test_viewer_transports_named_housing_and_panel():
    state, server = create_server({"host": "127.0.0.1", "port": 0})
    port = server.socket.getsockname()[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with connect(f"ws://127.0.0.1:{port}", max_size=None) as browser:
            browser.send("L:")
            deadline = time.monotonic() + 10
            while state.browser is None and time.monotonic() < deadline:
                time.sleep(0.01)
            result = subprocess.run(
                [sys.executable, "-m", "forge.build", "--send", str(port), "window_controller"],
                capture_output=True,
                text=True,
                timeout=20,
            )
            assert result.returncode == 0, result.stderr
            message = browser.recv(timeout=10)
            assert all(
                name in message for name in ("housing", "panel", "bracket", "left_foot", "right_foot", "coupling")
            )
    finally:
        server.shutdown()
        thread.join()


def test_external_model_with_relative_import_reaches_viewer(tmp_path):
    model = tmp_path / "window_controller"
    model.mkdir()
    (model / "helper.py").write_text("from build123d import Box\ndef shape(): return Box(1, 2, 3)\n")
    (model / "build.py").write_text(
        "from helper import shape\nfrom .helper import shape as relative_shape\n"
        "PART_NAMES = ('external', 'relative')\ndef build(): return (shape(), relative_shape())\n"
    )
    state, server = create_server({"host": "127.0.0.1", "port": 0})
    port = server.socket.getsockname()[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with connect(f"ws://127.0.0.1:{port}", max_size=None) as browser:
            browser.send("L:")
            deadline = time.monotonic() + 10
            while state.browser is None and time.monotonic() < deadline:
                time.sleep(0.01)
            for path in (str(model), "./window_controller", "window_controller"):
                result = subprocess.run(
                    [sys.executable, "-m", "forge.build", "--send", str(port), path],
                    cwd=tmp_path,
                    capture_output=True,
                    text=True,
                    timeout=20,
                )
                assert result.returncode == 0, result.stderr
                assert "external" in browser.recv(timeout=10)
    finally:
        server.shutdown()
        thread.join()


def test_models_under_forge_accept_local_absolute_and_relative_imports():
    models = Path(forge.build.__file__).resolve().parent / "models"
    with tempfile.TemporaryDirectory(prefix="viewer_test_", dir=models) as directory:
        model = Path(directory)
        (model / "viewer_test_helper.py").write_text("from build123d import Box\ndef shape(): return Box(1, 2, 3)\n")
        (model / "build.py").write_text(
            "from viewer_test_helper import shape\nfrom .viewer_test_helper import shape as relative_shape\n"
            "PART_NAMES = ('local', 'relative')\ndef build(): return (shape(), relative_shape())\n"
        )
        state, server = create_server({"host": "127.0.0.1", "port": 0})
        port = server.socket.getsockname()[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with connect(f"ws://127.0.0.1:{port}", max_size=None) as browser:
                browser.send("L:")
                deadline = time.monotonic() + 10
                while state.browser is None and time.monotonic() < deadline:
                    time.sleep(0.01)
                result = subprocess.run(
                    [sys.executable, "-m", "forge.build", "--send", str(port), model.name],
                    capture_output=True,
                    text=True,
                    timeout=20,
                )
                assert result.returncode == 0, result.stderr
                message = browser.recv(timeout=10)
                assert "local" in message and "relative" in message
        finally:
            server.shutdown()
            thread.join()
