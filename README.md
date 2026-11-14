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
`config/air_exchanger.yaml` for a provisional example. Export both parts:

```
uv run forge enclosure config/air_exchanger.yaml --no-show
```

Pass `--out-dir DIR` to write the SCAD and STL files elsewhere (nested directories are created; the default is `build/<config-stem>` under the project root; files are named `<config-stem>_box` and `<config-stem>_lid` with `.scad` and `.stl` extensions).

Without `--no-show`, the box opens in the viewer after both parts are exported.

The existing `forge render MODEL` and `forge preview MODEL` commands are unchanged.
Python callers can use `load_config(path)`, `EnclosureConfig`, `FloorConfig`,
`EdgeConfig`, `LidConfig`, `LidFastenerConfig`, `LidRegistrationConfig`, `ComponentConfig`, `MountConfig`,
`CutoutConfig`, `build_box(config)` and `build_lid(config)` from `forge.enclosure`.
Old flat configuration fields are rejected.

### Configuration

All lengths are finite millimetres. Dimensions and thicknesses are positive;
mount and cutout coordinates, allowances, padding and edge size are non-negative; layout coordinates may be negative. The box origin is its
outside bottom-left corner; X runs across width, Y across depth, Z upward.

- `height`: exterior box height, excluding the lid. Exterior width and depth are computed from the union of component footprints plus twice the padding and wall thickness. Legacy top-level `width` and `depth` are rejected.
- `padding`: uniform non-negative clearance from the footprint union to the inside walls.
- `wall_thickness`: thickness of the box walls.
- `floor.thickness`: floor thickness. `floor.min_material_below_pilot`: minimum
  remaining material above the outside bottom beneath both board-mount and box
  lid-boss blind pilots, not the lid's through clearance holes.
- `edges.style`: `ROUNDED` (default) or `CHAMFERED`; `edges.size`: radius or
  chamfer size, default 0 (square). Size cannot exceed wall or floor thickness
  or half lid thickness, and must be strictly less than half the interior width
  and depth. Lid clearance holes must remain on the flat face. Both parts share
  the maximum exterior footprint; box bottom and interior edges and the lid's
  exterior face perimeter are treated. The lid's mating perimeter remains square.
- `lid.thickness`: thickness of the separate lid, printed flat at Z=0.
  `lid.fastener` defines the four shared corner screws: `screw_diameter`,
  `pilot_allowance` (subtracted from screw diameter for the boss pilot),
  `pilot_depth` (down from the rim), `clearance_allowance` (added to screw
  diameter for the lid through holes), and `boss_diameter`. Bosses extend to
  both walls, even at zero edge size. Each axis is one boss radius from the
  outside edges, independent of wall thickness and possibly inside a wall.
  Corner and edge treatment must leave the pilot supported and lid holes on
  the flat face. Pilot diameter must be positive and the
  boss must provide at least 1 mm radial material around the screw.
- `lid.registration` is optional (omitted means no lip); it specifies positive
  `depth`, `thickness`, and non-negative per-side `clearance`. A continuous
  underside lip follows the treated inside wall footprint and curves around the boss footprints.
  Depth must leave space above the floor plus the full edge size (a conservative
  bound for either floor transition). To avoid disconnected lip islands, both enclosure dimensions
  must exceed twice the boss diameter plus twice the clearance. Tall mounts must clear the
  entire lip and clearance region; this conservative check accounts for faceted bosses at any
  export resolution and can reject physically clear mounts. The lid
  prints with its exterior face at Z=0 and lip upwards; assemble by rotating 180 degrees about
  X then translating by `[0, depth, height + lid.thickness]`. Calibrate the
  clearance with a test print.
- `components`: non-empty list of boards. Each has layout-coordinate `x`, `y`,
  physical `width`, `depth`, `alignment`, optional `rotation` in degrees (default
  zero), and optional `mounts`. Positive rotation is counterclockwise about the
  local origin. The rotated corners are normalized to their axis-aligned bounding
  rectangle; alignment places its named point at the layout anchor. The whole
  layout is translated so its minimum X and Y are at wall thickness plus padding.
  Mounts follow the same rotation and translation. Board fit and component
  collisions are not validated; standoff and boss collisions are validated.
- Each mount has `x`, `y` screw-axis coordinates local to the board lower-left;
  `height` from inside floor to standoff top; `screw_diameter`; radial
  `wall_thickness` around the screw; `pilot_allowance` subtracted from screw
  diameter; and `pilot_depth` down from the standoff top. Pilots may extend into
  the floor while leaving the specified minimum. Top-level mounts are rejected.
- `cutouts`: optional list; each has `wall`, `x`, `y`, `width`, `height`, and
  `alignment`. Walls are `FRONT` (Y=0), `BACK` (Y=depth), `LEFT` (X=0),
  `RIGHT` (X=width). Cutout X is horizontal from the wall's left as viewed from
  outside; Y is height above the outside bottom. Openings may reach the rim;
  this removes rim support and a registration lip can obstruct the opening.

Alignment names for components and cutouts are `CENTER`, `TOP`, `BOTTOM`,
`LEFT`, `RIGHT`, `UPPER_LEFT`, `UPPER_RIGHT`, `LOWER_LEFT`, and `LOWER_RIGHT`.
The named point is placed at the anchor. Validation uses 0.01 mm placement
clearance and conservatively rejects bounding-box cutout collisions and reserves
space for corner and floor-edge material. Boss axes are inset from each outer
edge by the boss radius. Cutters extend 0.01 mm only for Boolean robustness. Choose screw lengths
so penetration into each blind pilot is less than its depth; screws must not
bottom out.

All example dimensions and placements are provisional, with no assumed cable
openings. Measure the boards and test print: self-tapping pilot sizing depends
on screw, material and printer. This design does not guarantee board fit or
board heights, registration-to-board clearance, or mains safety. Mains applications require appropriate insulation, separation,
material and cable retention.
