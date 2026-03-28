import importlib
import sys

import click


@click.group()
def main() -> None:
    pass


@main.command()
@click.argument("model")
@click.option("--fn", default=64, show_default=True, help="OpenSCAD $fn resolution")
@click.option("--no-show", is_flag=True, help="Skip opening the viewer")
def render(model: str, fn: int, no_show: bool) -> None:
    """Render a model to STL."""
    module_path = f"forge.models.{model}"
    try:
        module = importlib.import_module(module_path)
    except ModuleNotFoundError:
        click.echo(f"Error: no model named '{model}' found in forge.models", err=True)
        sys.exit(1)

    if not hasattr(module, "build"):
        click.echo(f"Error: {module_path} has no build() function", err=True)
        sys.exit(1)

    from forge.render import render as render_model

    geometry = module.build()
    includes = getattr(module, "SCAD_INCLUDES", None)
    stl_path = render_model(geometry, name=model, fn=fn, show=not no_show, includes=includes)
    click.echo(f"STL written to {stl_path}")
