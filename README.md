# Grado's 3d modeling library

Current project: [window controller](projects/window-controller/README.md). Other
projects: [air exchanger](projects/air-exchanger/README.md) and [cat bowl arm](projects/cat-bowl-arm/README.md).

## Development setup

After cloning, install the git pre-commit hook to run ruff on staged files:

```
make install-hooks
```

## Build and preview

The `window_controller` pilot is a configurable window-controller housing and flat panel;
edit `src/forge/models/window_controller/config.py` to change its dimensions.
Models use build123d; the supported commands are `forge build` and `forge snapshot`.

The nested config uses mm and degrees. Housing width and slope determine panel
width and length; shared interface patterns determine mating hole centers. Motor
bolt offsets are relative to the shaft; shelf coordinates are panel-local.
Housing short height 15 and angle 45 preserve the current v2 body; v1 uses
15 and 47. Other defaults follow the v1 fitting prototypes. The motor envelope
is approximate; shaft and crank socket profiles are provisional gauge assumptions,
not verified measurements (the 12 mm shelf opening is not the shaft diameter).
The 3.4 mm shelf holes are screw clearances, not measured motor thread sizes;
the 12 mm motor projection is an estimate, not an established flat length.
The body includes two integral ears, four blind panel pilots and two rear
restraint attachment holes. The panel has four through clearance holes and an
upright motor shelf with openings and a gusset. The assembly view also shows
the restraint bracket, two feet and coupling as separate parts.
Housing interface checks do not establish physical fit, strength or safety;
this is a provisional unpowered fitting prototype, not validated for powered use.

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) on macOS,
then from the repository terminal (or an Emacs shell), run:

```sh
uv run forge build window_controller            # export printable parts
uv run forge build src/forge/models/window_controller  # model directory
uv run forge build window_controller -w         # live preview and export
```

The part argument must be given explicitly: either the short name or an
ordinary path to the part directory (relative or absolute, trailing slash
optional), so shell path completion works as usual in zsh and Emacs vterm
with no special setup. A bare name selects a matching directory in the current
working directory first; otherwise it resolves under `src/forge/models`.
A trailing slash makes it an explicit path in the current directory, even if
it does not exist.

A normal build exports STL files. Watch mode starts a local viewer; keep
the command running while viewing, and press Ctrl-C to close the server. The
viewer supports interactive rotation and zoom. Watch mode starts a fresh build after each change and
keeps watching after build errors; it rebuilds after the browser reconnects.
Python changes under `src/forge` and the selected part directory trigger a rebuild. See the [project guide](projects/window-controller/README.md) for configuration.

For the enclosure example, run `uv run forge build enclosure projects/air-exchanger/config.yaml`.
For headless images, run `uv run forge snapshot build/window_controller/default/foot.stl`.
