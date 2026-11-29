import hashlib
import importlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import webbrowser
from contextlib import contextmanager
from pathlib import Path

import click
from build123d import export_stl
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
    for name in list(sys.modules):
        if name == package_name or name.startswith(package_name + "."):
            del sys.modules[name]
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


def export_model(model: Model, out_dir: Path, selected: str | None):
    parts = [p for p in model.parts if selected is None or p.name == selected]
    if not parts:
        raise ValueError(f"Unknown part {selected!r}; available: {', '.join(p.name for p in model.parts)}")
    for part in parts:
        if part.name in (".", "..") or any(c in part.name for c in "/\\\0"):
            raise ValueError(f"Unsafe part name: {part.name!r}")
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = out_dir / ".forge-outputs.json"
    if manifest.is_symlink():
        raise ValueError(f"Unsafe manifest: {manifest}")
    if manifest.exists():
        data = json.loads(manifest.read_text())
        if (
            not isinstance(data, dict)
            or set(data) != {"forge_output_manifest", "outputs"}
            or data["forge_output_manifest"] != 1
            or not isinstance(data["outputs"], dict)
            or any(
                not isinstance(name, str)
                or not name.endswith(".stl")
                or any(c in name for c in "/\\\0")
                or not isinstance(digest, str)
                or re.fullmatch(r"[0-9a-f]{64}", digest) is None
                for name, digest in data["outputs"].items()
            )
        ):
            raise ValueError(f"Unrecognized output manifest: {manifest}")
        owned = data["outputs"]
    else:
        owned = {}
    with tempfile.TemporaryDirectory(prefix=".forge-", dir=out_dir) as temp:
        stage = Path(temp)
        paths = []
        for part in parts:
            name = f"{part.name}.stl"
            target = out_dir / name
            if target.is_symlink() or (
                target.exists()
                and (not target.is_file() or owned.get(name) != hashlib.sha256(target.read_bytes()).hexdigest())
            ):
                raise ValueError(f"Refusing to overwrite unrelated file: {target}")
            if not export_stl(part.shape, stage / name, tolerance=0.01, angular_tolerance=0.1):
                raise ValueError(f"STL export failed for {part.name}")
            owned[name] = hashlib.sha256((stage / name).read_bytes()).hexdigest()
            paths.append(target)
        (stage / manifest.name).write_text(json.dumps({"forge_output_manifest": 1, "outputs": owned}, sort_keys=True))
        targets = paths + [manifest]
        backups = {}
        for index, target in enumerate(targets):
            if target.exists():
                backup = stage / f"backup-{index}"
                shutil.copy2(target, backup)
                backups[target] = backup
        published = []
        try:
            for target in targets:
                os.replace(stage / target.name, target)
                published.append(target)
        except OSError:
            for target in reversed(published):
                if target in backups:
                    os.replace(backups[target], target)
                else:
                    target.unlink()
            raise
    return paths


def run_export(part: Path, config: Path | None, out_dir: Path, selected: str | None, send: int | None):
    sys.path.extend([str(part), str(part.parent)])
    try:
        module = load_model(part)
        result = module.build(load_config(config, module.Config) if config else module.Config())
        if not isinstance(result, Model):
            raise ValueError("Model must return forge.model.Model")
        paths = export_model(result, out_dir, selected)
        for path in paths:
            click.echo(path)
        if send is not None:
            parts = [p for p in result.parts if selected is None or p.name == selected]
            try:
                show(
                    *[i.location * p.shape for p in parts for i in p.instances],
                    names=[i.name for p in parts for i in p.instances],
                    port=send,
                    orbit_control=True,
                    cursor_pivot=False,
                )
            except Exception as exc:
                raise click.ClickException(f"Preview failed after STL export for {part}: {exc}") from exc
    except click.ClickException:
        raise
    except Exception as exc:
        raise click.ClickException(f"Build failed for {part}: {exc}") from exc
    finally:
        del sys.path[-2:]


def watch_export(part: Path, config: Path | None, out_dir: Path, selected: str | None):
    config = config.resolve() if config else None
    with viewer() as (state, port):
        wait_for_browser(state)
        command = [
            sys.executable,
            "-m",
            "forge.cli",
            "build",
            str(part),
            "--out-dir",
            str(out_dir.resolve()),
            "--send",
            str(port),
        ]
        if config:
            command.append(str(config))
        if selected:
            command.extend(["--part", selected])

        def rebuild():
            try:
                subprocess.run(command, check=True)
            except (subprocess.CalledProcessError, OSError) as exc:
                click.echo(f"Rebuild process failed: {exc}", err=True)

        rebuild()
        click.echo("Watching for changes; press Ctrl-C to stop.")
        connected = True
        for changes in watch(
            SOURCE,
            *([part] if not part.is_relative_to(SOURCE) else []),
            *([config] if config else []),
            watch_filter=lambda _change, path: path.endswith(".py") or (config is not None and Path(path) == config),
            yield_on_timeout=True,
            rust_timeout=1000,
        ):
            if state.browser is None:
                connected = False
            elif changes or not connected:
                rebuild()
                connected = True


if __name__ == "__main__":
    main()
