# Forge

Forge is a Python CAD workspace for designing and exporting parametric 3D-printable parts with [build123d](https://build123d.readthedocs.io/). Build named STL parts, inspect assemblies in a live viewer, or generate headless snapshots.

## Featured: window controller

A motorized casement-window opener for ventilating a 3D printer, with an ESP-based controller and Home Assistant integration. The project has been printed, assembled and put to work; the image below is a render of the current repository model, not a photograph.

![Rendered window controller assembly](projects/window-controller/images/assembly.png)

[Explore the window controller](projects/window-controller/README.md)

## Projects

- [Window controller](projects/window-controller/README.md) — enclosure and motor mount for a remote window opener.
- [Air exchanger](projects/air-exchanger/README.md) — an example configuration for the reusable enclosure model.
- [Cat bowl arm](projects/cat-bowl-arm/README.md) — a hinged arm for a raised bowl.

## Get started

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.12 or newer, then from the repository root:

```sh
uv sync
uv run forge build window_controller -o /tmp/forge-window-build
uv run forge build window_controller -w -o /tmp/forge-window-build
uv run forge snapshot window_controller -o /tmp/forge-window-snapshots
```

The first build exports printable STLs. Watch mode opens the interactive assembly viewer and rebuilds on changes; leave it running and press Ctrl-C to stop. Snapshot generates isometric and axis views as PNGs without a browser. Choose fresh output directories for these examples; snapshot refuses to overwrite existing images unless `--overwrite` is supplied. Models can also be selected by directory path, and `forge snapshot` accepts an STL path.

See the [model and CLI guide](docs/model-contract.md) for configuration, output handling and more options.

## Tests

Run `uv run pytest` for the full geometry suite, which can take several minutes. Four known tests for the window controller's ear-root fillets currently fail.
