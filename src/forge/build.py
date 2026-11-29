import importlib
import importlib.util
import os
import subprocess
import sys
import threading
import time
import types
import webbrowser
from contextlib import contextmanager
from pathlib import Path

import click
from ocp_viewer import show
from ocp_viewer.server import create_server
from watchfiles import watch

from forge.model import Model, load_config

SOURCE = Path(__file__).resolve().parent


@contextmanager
def viewer():
    # An ephemeral port avoids colliding with another running viewer.
    state, server = create_server(
        {
            "host": "127.0.0.1",
            "port": 0,
            "control": "orbit",
            "cursor_pivot": False,
        }
    )
    port = server.socket.getsockname()[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{port}"
        if not webbrowser.open(url):
            raise click.ClickException("Could not open a browser. Set a working default browser and retry.")
        click.echo(f"Opening viewer at {url}")
        yield state, port
    finally:
        server.shutdown()
        if state.browser is not None:
            state.browser.close()
        thread.join()


def wait_for_close():
    while True:
        time.sleep(1)


def wait_for_browser(state):
    deadline = time.monotonic() + 30
    while state.browser is None:
        if time.monotonic() >= deadline:
            raise click.ClickException("Viewer browser did not connect within 30 seconds.")
        time.sleep(0.1)


def part_from_value(_ctx, _param, value):
    path = Path(value).expanduser()
    if (
        not path.is_absolute()
        and len(path.parts) == 1
        and not value.startswith(".")
        and not value.endswith((os.sep, os.altsep or os.sep))
        and not path.is_dir()
    ):
        path = SOURCE / "models" / path
    path = path.resolve()
    if not path.is_dir():
        raise click.BadParameter(f"{path} is not a directory")
    if not (path / "build.py").is_file():
        raise click.BadParameter(f"{path} does not contain build.py")
    return path


def load_model(path: Path):
    models = SOURCE / "models"
    if path.parent == models and path.name.isidentifier():
        return importlib.import_module(f"forge.models.{path.name}.build")

    package_name = "_forge_viewer_model"
    init = path / "__init__.py"
    if init.is_file():
        spec = importlib.util.spec_from_file_location(package_name, init, submodule_search_locations=[str(path)])
        package = importlib.util.module_from_spec(spec)
        sys.modules[package_name] = package
        spec.loader.exec_module(package)
    else:
        package = types.ModuleType(package_name)
        package.__path__ = [str(path)]
        sys.modules[package_name] = package
    return importlib.import_module(f"{package_name}.build")


@click.command()
@click.argument("part", callback=part_from_value)
@click.argument("config", required=False, type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("-w", "--watch", "watch_mode", is_flag=True, help="Rebuild when Python source changes.")
@click.option("--send", type=int, hidden=True)
def main(part: Path, config: Path | None, watch_mode: bool, send: int | None) -> None:
    """Build and display a new-style part, given by short name or path."""
    if send is not None:
        sys.path.extend([str(part), str(part.parent)])
        try:
            module = load_model(part)
            if config is not None:
                result = module.build(load_config(config, module.Config))
            else:
                result = module.build()
            if isinstance(result, Model):
                shapes = [instance.location * part.shape for part in result.parts for instance in part.instances]
                names = [instance.name for part in result.parts for instance in part.instances]
            else:
                shapes, names = result, list(module.PART_NAMES)
            show(*shapes, names=names, port=send, orbit_control=True, cursor_pivot=False)
        except Exception as exc:
            raise click.ClickException(f"Build failed for {part}: {exc}") from exc
        finally:
            del sys.path[-2:]
        return

    with viewer() as (state, port):
        wait_for_browser(state)
        command = [sys.executable, "-m", "forge.build", "--send", str(port), str(part)]
        if config is not None:
            config = config.resolve()
            command.append(str(config))

        def rebuild():
            subprocess.run(command, check=True)

        if not watch_mode:
            try:
                rebuild()
            except subprocess.CalledProcessError as exc:
                raise click.ClickException(f"Build failed: {exc}") from exc
            click.echo("Press Ctrl-C to close the viewer.")
            wait_for_close()
            return

        def try_rebuild():
            try:
                rebuild()
            except (subprocess.CalledProcessError, OSError, RuntimeError) as exc:
                click.echo(f"Build failed: {exc}", err=True)

        try_rebuild()
        click.echo("Watching for changes; press Ctrl-C to stop.")
        connected = True
        for changes in watch(
            SOURCE,
            *([part] if not part.is_relative_to(SOURCE) else []),
            *([config] if config is not None else []),
            watch_filter=lambda _change, path: path.endswith(".py") or (config is not None and Path(path) == config),
            yield_on_timeout=True,
            rust_timeout=1000,
        ):
            if state.browser is None:
                connected = False
            elif changes or not connected:
                try_rebuild()
                connected = True


if __name__ == "__main__":
    main()
