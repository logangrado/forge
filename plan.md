# Parametric enclosure implementation plan

> Historical design plan: the current configuration schema and behavior are documented in `README.md` and `src/forge/enclosure/config.py`. Subsequent iterations added components, edge treatment and nested floor, edges and lid configuration.

## Existing project

Forge builds OpenSCAD geometry in Python with SolidPython2. Model modules expose a no-argument `build()` for `forge render MODEL` and `forge preview MODEL`; the renderer exports one geometry object as SCAD and STL. Pydantic and pytest are already project dependencies. YAML parsing requires a new dependency.

## Scope and interface

Generate an open-top rectangular box with individual board standoffs, rectangular wall cutouts, and a separate screw-on lid. Dimensions are in millimetres. No component abstraction, board-fit guarantee, or mains-safety certification is included.

- Box dimensions are external width, depth and height; height excludes the lid. Origin is the outside bottom-left corner, X across width, Y across depth and Z upward.
- Each component specifies board width and depth, box-coordinate X/Y and alignment, and contains mounting entries in board-local coordinates measured from the lower-left corner. Each mount specifies its screw diameter and standoff height, measured from the inside floor. Board dimensions determine alignment only; board fit and collisions are not validated.
- Each cutout specifies wall, x, y, width, height and alignment. Walls are FRONT (Y=0), BACK (Y=depth), LEFT (X=0), and RIGHT (X=width). Cutout x is horizontal from the wall's left edge as viewed from outside; y is upward from outside Z=0. Alignment positions the rectangle relative to that anchor. Openings pass through the wall.
- Wall, floor and lid thickness, lid screw diameter, pilot-hole sizing and supporting material are configurable. Use self-tapping pilot holes; document that pilot sizing depends on screw, material and printer and needs a test print.
- The lid sits on the rim with clearance holes aligned with pilot holes in four internal corner bosses. Output the box and lid as separate printable parts. Define pilot-hole depth and minimum remaining floor material explicitly; lid screws must not bottom out.
- Validate dimensions and feature placement, including standoffs and bosses outside the interior, standoffs exceeding the available height, and cutouts intersecting the floor, rim, standoffs or lid bosses. Reject overlaps that would compromise the features; specify tolerances in the implementation.

## File layout and responsibilities

```text
src/forge/enclosure/
    __init__.py                    # public parameters and build functions
    config.py                      # reusable configuration models and validation
    geometry.py                    # box and lid construction
config/air_exchanger.yaml          # one configuration for both printable parts
src/forge/cli.py                   # parameterized enclosure export
tests/test_enclosure.py            # public behavior and geometry tests
README.md                          # usage, export and safety notes
```

- The enclosure package contains general parametric code, not air-exchanger-specific configuration. Pydantic models `ComponentConfig`, `MountConfig`, `CutoutConfig`, and `EnclosureConfig` hold and validate inputs. Public `build_box(config)` and `build_lid(config)` return SolidPython2 geometry. Private helpers construct the shell, standoffs, lid bosses and wall-cutting solids, and derive shared fastener positions. Validation belongs at the input boundary and should report actionable errors.
- Add a YAML configuration loader that validates parsed data through the same public models. Declare a YAML parsing dependency.
- The example YAML has eight individual mounts using the 35.5 × 79 mm M2 and 33 × 45 mm M3 patterns, with no assumed cable openings. Box dimensions and pattern placement are clearly provisional.
- Extend the CLI to accept a YAML path and a box-or-lid part selection, then load that single configuration and call the corresponding generic build function. Export each selected part separately through the existing renderer. Do not add enclosure-specific model modules. Preserve existing model commands.
- Document the Python API, YAML format, coordinate conventions, parameterized CLI usage, calibration and limitations. Mains applications require appropriate insulation, separation, material and cable retention.

## Configuration model

The YAML maps directly to these Pydantic models. All lengths are millimetres; all numeric dimensions are finite and positive, except non-negative coordinates and allowances. Lists default to empty. The exact defaults, if any, should not hide provisional air-exchanger measurements.

```python
from typing import Literal
from pydantic import BaseModel, Field

class MountConfig(BaseModel):
    x: float
    y: float
    screw_diameter: float
    height: float  # inside floor to top
    wall_thickness: float  # radial material around the pilot
    pilot_allowance: float  # screw diameter minus pilot diameter
    pilot_depth: float

class ComponentConfig(BaseModel):
    x: float  # box-coordinate anchor
    y: float
    width: float  # board footprint
    depth: float
    alignment: Literal[
        "CENTER", "TOP", "BOTTOM", "LEFT", "RIGHT",
        "UPPER_LEFT", "UPPER_RIGHT", "LOWER_LEFT", "LOWER_RIGHT",
    ]
    mounts: list[MountConfig] = Field(default_factory=list)

class CutoutConfig(BaseModel):
    wall: Literal["FRONT", "BACK", "LEFT", "RIGHT"]
    x: float
    y: float
    width: float
    height: float
    alignment: Literal[
        "CENTER", "TOP", "BOTTOM", "LEFT", "RIGHT",
        "UPPER_LEFT", "UPPER_RIGHT", "LOWER_LEFT", "LOWER_RIGHT",
    ]

class EnclosureConfig(BaseModel):
    width: float
    depth: float
    height: float
    wall_thickness: float
    floor_thickness: float
    lid_thickness: float

    lid_screw_diameter: float
    lid_pilot_allowance: float    # screw diameter minus pilot diameter
    lid_clearance_allowance: float  # added to screw diameter
    lid_boss_diameter: float
    lid_pilot_depth: float
    min_floor_thickness: float    # material below blind holes

    components: list[ComponentConfig] = Field(default_factory=list)
    cutouts: list[CutoutConfig] = Field(default_factory=list)
```

Use separate `x` and `y` fields rather than a two-element list: their meaning is visible in YAML and validation errors. Component coordinates are box-local; mount coordinates are relative to the board's lower-left corner. Alignment names describe the point on the opening placed at `(x, y)`; for example, `LOWER_LEFT` puts the opening above and to the right of the anchor. `TOP` and `BOTTOM` are horizontally centered, and `LEFT` and `RIGHT` are vertically centered. All literal and enum values use ALL_CAPS.

Each mount owns its supporting-material and pilot-hole settings, so mounts can differ and `MountConfig` contains everything needed to construct a standoff. Both parts use the same enclosure configuration. A mount pilot is centered on the mount and bored down from its top; a lid pilot is bored down from the rim. The pilot diameters are the corresponding screw diameters minus their allowances, and the lid clearance-hole diameter is screw diameter plus clearance allowance. The actual screw length is selected separately: its penetration into the boss must be less than the pilot depth. No model can guarantee that an unspecified screw will not bottom out.

Validate positive resulting pilot diameters, adequate radial material and interior space, and that blind holes leave the specified minimum material above the outside bottom. Reject pilot depths that extend below the supporting geometry. Validate mounting and boss positions, pairwise feature overlaps, and cutout collisions using documented clearances; reject unsupported placements with actionable errors. Lid bosses run from the inside floor to the rim and attach to the adjacent walls; their centers and exact wall overlap are derived consistently for geometry and validation. The lid is emitted flat at Z=0 for printing, with matching XY fastener positions.

## Geometry decomposition

These are planned internal seams, not additional public API. `Solid` means `solid2.OpenSCADObjectPlus`; `Point2D` means `tuple[float, float]`. Only the top-level composition functions need the entire enclosure configuration. Component builders produce isolated solids in local coordinates; composition places them and performs the unions and subtractions. Keep validation in the configuration layer.

| Function | Responsibility |
| --- | --- |
| `build_box(config: EnclosureConfig) -> Solid` | Compose the shell and positioned standoffs and bosses; subtract positioned pilot holes and wall cutouts. |
| `build_lid(config: EnclosureConfig) -> Solid` | Compose the lid slab and subtract clearance holes at the shared fastener positions. |
| `_build_shell(width: float, depth: float, height: float, wall_thickness: float, floor_thickness: float) -> Solid` | Build the open-top shell at the box origin. |
| `_build_standoff(mount: MountConfig) -> Solid` | Build a complete, drilled standoff at the local origin using its own settings; the caller places it at the mount axis and floor. |
| `_lid_fastener_positions(width: float, depth: float, wall_thickness: float, boss_diameter: float) -> tuple[Point2D, ...]` | Derive four corner axes consistently for the box, lid and validation. |
| `_build_lid_boss(diameter: float, height: float, pilot_diameter: float, pilot_depth: float) -> Solid` | Build a complete, drilled boss at the local origin; the caller positions it so it connects to the floor and adjoining walls. |
| `_build_cutout(cutout: CutoutConfig, *, wall_thickness: float) -> Solid` | Build a wall-local rectangular cutter, resolving alignment at the local anchor; the caller transforms it to the chosen box wall. |
| `_build_lid_blank(width: float, depth: float, thickness: float) -> Solid` | Create the external-width-by-depth lid slab at print orientation. |
| `_build_lid_clearance_hole(diameter: float, thickness: float) -> Solid` | Create one local through-hole cutter; the caller positions it at a fastener axis. |

The drilled component builders return isolated solids rather than accepting and modifying a box. Where a pilot must extend below the component into the floor, compose its cutter at box level instead so the blind hole remains continuous; its placement and depth must match validation.

Use a small documented geometry-only overlap for Boolean operations where needed; it must not silently relax placement validation. If validation and geometry require the same derived positions or dimensions, place the shared calculation where both can use it without circular imports.

## Implementation and testing plan

1. Define the YAML and parameter contracts, including configurable material, fastener, pilot-hole depth and remaining-floor requirements.
2. Write public-contract tests first. Cover invalid dimensions and pilot sizes, empty and multiple mount/cutout lists, feature bounds and overlaps, standoff height, cutout intersections and boundary tolerances.
3. Implement the reusable models and geometry. Add behavioral geometry tests before each feature; check all wall orientations and alignments, mounting-axis positions, standoff heights, pilot-hole diameters and matching lid fasteners via rendered geometry or cross-sections, not private helper names.
4. Add the YAML loader and provisional air-exchanger configuration, and extend the CLI to export either part from a supplied configuration. Test both part selections and invalid configurations while preserving existing model commands.
5. With OpenSCAD available, render both example parts using the existing CLI and inspect bounds, nonempty watertight geometry and connectivity. Use existing mesh tooling if available; do not silently add an undeclared dependency. If tooling is unavailable, document precisely which checks remain unverified.
6. Run pytest and Ruff using the project environment, and document usage and outcomes. Physical screw fit and actual board fit need a calibration print and measurements; rendering alone cannot verify them.
