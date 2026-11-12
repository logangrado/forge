# Grado's 3d modeling library

## Development setup

Install OpenSCAD and ensure `openscad` is on `PATH`; it is required to run the
geometry and export tests. Install Python dependencies with `uv sync`, then run
`uv run pytest`.

After cloning, install the git pre-commit hook to run ruff on staged files:

```
make install-hooks
```

## Parametric enclosure

Install dependencies with `uv sync`. One YAML file describes both parts; see
`config/air_exchanger.yaml` for a provisional example. Export separately:

```
uv run forge enclosure config/air_exchanger.yaml box --no-show
uv run forge enclosure config/air_exchanger.yaml lid --no-show
```

Pass `--out-dir DIR` to write the SCAD and STL files elsewhere (nested directories are created; the default is `build/<config-stem>_<part>` under the project root).

The existing `forge render MODEL` and `forge preview MODEL` commands are unchanged.
Python callers can use `load_config(path)`, `EnclosureConfig`, `ComponentConfig`, `MountConfig`,
`CutoutConfig`, `build_box(config)` and `build_lid(config)` from
`forge.enclosure`. All dimensions are millimetres. The origin is the outside
bottom-left corner; X is width, Y depth and Z height. Box height excludes the lid.
Each component describes a board footprint with width and depth, an X/Y box anchor
and an alignment (the same uppercase names used for cutouts). The named point on
the footprint is placed at the anchor, with upper toward increasing Y. Mount X/Y
are screw axes local to the board lower-left; height is measured above the inside
floor. Width and depth only determine alignment: board fit and board collisions
are not validated, and rotation is not supported. Top-level mounts are not
supported. Each
mount has its own screw diameter, radial wall thickness, pilot allowance (screw
minus pilot diameter), and pilot depth. The four lid bosses have shared settings;
lid clearance allowance is added to screw diameter. The lid is printed flat at
Z=0 with matching XY holes. `edge_style` is `ROUNDED` (default) or
`CHAMFERED`; `edge_size` defaults to 0 (square) and may not exceed wall,
floor thickness or half the lid thickness, and must be strictly less than half
the interior width and depth. Lid clearance holes must remain on the flat face.
Both parts share the same maximum exterior footprint; box bottom and interior
edges and both lid perimeter edges are treated, with central mating surfaces flat.
Bosses extend to both walls even at size zero. Placement validation conservatively
reserves space for the added corner and floor-edge material.

Cutout walls are `FRONT` (Y=0), `BACK` (Y=depth), `LEFT` (X=0), `RIGHT`
(X=width). X is measured from the wall's left as viewed from outside; Y is
height above the outside bottom. Alignment places the named point of the opening
at that anchor: `CENTER`, `TOP`, `BOTTOM`, `LEFT`, `RIGHT`, `UPPER_LEFT`,
`UPPER_RIGHT`, `LOWER_LEFT`, or `LOWER_RIGHT`. Lists may be empty. Validation
uses 0.01 mm placement clearance and conservatively rejects bounding-box cutout
collisions. Bosses overlap each adjacent wall by 0.5 mm. Cutters extend by
0.01 mm only for Boolean robustness. Minimum floor thickness applies beneath
blind pilot holes; screw penetration must be less than pilot depth.

All example dimensions and placements are provisional, with no assumed cable
openings. Measure the boards and test print: self-tapping pilot sizing depends
on screw, material and printer. This design does not guarantee board fit or
mains safety. Mains applications require appropriate insulation, separation,
material and cable retention.
