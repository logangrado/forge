import importlib
import os
import sys
import tempfile
from pathlib import Path

import click
import numpy as np
import yaml
from pydantic import ValidationError

from forge.build import part_from_value
from forge.enclosure import build_box, build_lid, load_config
from forge.render import default_out_dir
from forge.render import render as render_model
from forge.snapshot import load_scene
from forge.snapshot import render as render_snapshot


@click.group()
def main() -> None:
    pass


def _load_model(model: str):
    """Import a model module, validating it has a build() function."""
    module_path = f"forge.models.{model}"
    try:
        module = importlib.import_module(module_path)
    except ModuleNotFoundError:
        click.echo(f"Error: no model named '{model}' found in forge.models", err=True)
        sys.exit(1)
    if not hasattr(module, "build"):
        click.echo(f"Error: {module_path} has no build() function", err=True)
        sys.exit(1)
    return module


@main.command()
@click.argument("model")
@click.option("--fn", default=64, show_default=True, help="OpenSCAD $fn resolution")
@click.option("--no-show", is_flag=True, help="Skip opening the viewer")
def render(model: str, fn: int, no_show: bool) -> None:
    """Render a model to STL."""
    from forge.render import render as render_model

    module = _load_model(model)
    geometry = module.build()
    includes = getattr(module, "SCAD_INCLUDES", None)
    stl_path = render_model(geometry, name=model, fn=fn, show=not no_show, includes=includes)
    click.echo(f"STL written to {stl_path}")


@main.command()
@click.argument("model")
@click.option("--fn", default=32, show_default=True, help="OpenSCAD $fn resolution (lower = faster)")
def preview(model: str, fn: int) -> None:
    """Render preview PNGs from multiple angles (perspective, top, front, side)."""
    from forge.render import preview as preview_model

    module = _load_model(model)
    geometry = module.build()
    includes = getattr(module, "SCAD_INCLUDES", None)
    png_paths = preview_model(geometry, name=model, fn=fn, includes=includes)
    for p in png_paths:
        click.echo(p)


@main.command()
@click.argument("config_path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--fn", default=64, show_default=True, help="OpenSCAD $fn resolution")
@click.option("--no-show", is_flag=True, help="Skip opening the viewer")
@click.option(
    "--out-dir",
    type=click.Path(file_okay=False, dir_okay=True, exists=False, path_type=Path),
    default=None,
    help="Directory to write SCAD and STL files (created if missing)",
)
def enclosure(config_path: Path, fn: int, no_show: bool, out_dir: Path | None) -> None:
    """Render both parts from an enclosure YAML configuration."""
    try:
        config = load_config(config_path)
    except (OSError, UnicodeError, yaml.YAMLError, ValidationError) as exc:
        raise click.ClickException(str(exc)) from exc
    if out_dir is None:
        out_dir = default_out_dir(config_path.stem)
    for part, builder in (("lid", build_lid), ("box", build_box)):
        geometry = builder(config)
        try:
            path = render_model(
                geometry, name=f"{config_path.stem}_{part}", fn=fn, show=part == "box" and not no_show, out_dir=out_dir
            )
        except (OSError, RuntimeError) as exc:
            raise click.ClickException(f"Rendering failed: {exc}") from exc
        click.echo(f"STL written to {path}")


@main.command("build")
@click.argument("model", callback=part_from_value)
@click.argument("config", required=False, type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--out-dir", "--out", "-o", type=click.Path(file_okay=False, path_type=Path))
@click.option("--part", "selected")
@click.option("--watch", "-w", "watch_mode", is_flag=True)
@click.option("--send", type=int, hidden=True)
def build(
    model: Path, config: Path | None, out_dir: Path | None, selected: str | None, watch_mode: bool, send: int | None
):
    """Export printable parts from MODEL, optionally using a YAML CONFIG."""
    from forge.build import run_export, watch_export

    out_dir = out_dir or Path("build") / model.name / (config.stem if config else "default")
    if watch_mode:
        watch_export(model, config, out_dir, selected)
    else:
        run_export(model, config, out_dir, selected, send)


@main.command()
@click.argument("target")
@click.argument("config", required=False, type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--out-dir", "-o", type=click.Path(file_okay=False, path_type=Path))
@click.option("--part", "selected")
@click.option("--camera", type=float, nargs=3)
@click.option("--target", "look_at", type=float, nargs=3)
@click.option("--overwrite", is_flag=True, help="Replace existing PNG files.")
def snapshot(target, config, out_dir, selected, camera, look_at, overwrite):
    """Write headless PNG views of an STL or configured model."""
    try:
        if (camera is None) != (look_at is None):
            raise ValueError("--camera and --target must be supplied together")
        scene, name = load_scene(target, config, selected)
        if camera is not None:
            direction = np.asarray(camera) - np.asarray(look_at)
            views = {"custom": direction}
        else:
            views = {"iso": (1, -1, 1), "x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}
        out_dir = out_dir or Path("build") / name / (config.stem if config else "default") / "snapshots"
        paths = {view: out_dir / f"{view}.png" for view in views}
        for path in paths.values():
            if path.is_symlink() or (path.exists() and (not overwrite or not path.is_file())):
                raise ValueError(f"Refusing to overwrite existing output: {path}")
        out_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".forge-snapshot-", dir=out_dir) as temp:
            for view, direction in views.items():
                render_snapshot(scene, direction).save(Path(temp) / f"{view}.png")
            for view, path in paths.items():
                staged = Path(temp) / f"{view}.png"
                if overwrite:
                    os.replace(staged, path)
                else:
                    os.link(staged, path)
                click.echo(path)
    except click.ClickException:
        raise
    except Exception as exc:
        raise click.ClickException(f"Snapshot failed: {exc}") from exc


if __name__ == "__main__":
    main()
