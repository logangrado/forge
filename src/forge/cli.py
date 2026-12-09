import os
import tempfile
from pathlib import Path

import click
import numpy as np

from forge.build import part_from_value
from forge.snapshot import load_scene
from forge.snapshot import render as render_snapshot


@click.group()
def main() -> None:
    pass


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
