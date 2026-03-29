import importlib
import sys

import click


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
