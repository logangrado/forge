# Task: air-exchanger

**Status**: complete
**Branch**: hatchery/air-exchanger
**Created**: 2026-11-11 17:49

## Objective

Build a reusable parametric enclosure for an air exchanger control board.

## Summary

- `src/forge/enclosure/` provides validated YAML configuration and box/lid geometry. `forge enclosure CONFIG` exports both parts to `build/<config-stem>/` or `--out-dir`, opens only the box unless `--no-show` is set, and no longer accepts a part argument. A failed second export can leave the first part on disk. README documents all fields and coordinate conventions.
- Each component has a footprint, layout position, alignment, arbitrary counterclockwise rotation and local mounts. Alignment refers to the rotated footprint's bounding rectangle. The combined bounds are translated into box coordinates and expanded by padding to the inside walls; box width/depth are derived and height remains explicit. At least one component is required; old explicit width/depth fields are rejected. Component overlap and physical board fit are not validated.
- Both parts have configurable rounded or chamfered edges; the lid's box-facing perimeter remains square for wall contact. Box lid bosses project to adjoining walls; each screw axis is one boss radius from the outside edges, allowing wall and boss material to overlap. Shared axes align box pilots and lid clearance holes.
- `floor.min_material_below_pilot` protects the box bottom under board-mount and lid-boss pilot holes, not the lid's through holes. Screw lengths, pilot sizes and physical safety need calibration.
- The example derives to 161 × 79 × 30 mm. Both component anchors are LEFT-aligned at y=0, with an 11 mm gap. The second board is rotated 90° counterclockwise, with two M2 rear mounts and two M3 front mounts; all board-mount pilots are 5 mm deep. Three wall cutouts use outside-view wall coordinates: a centered 15 × 10 mm left opening, and 10 × 10 mm and 25 × 10 mm back openings, the latter centered on the second board. The user reports the enclosure printed and worked well.
- `lid.registration` optionally adds a continuous inset lip following the treated interior and boss contours, with configurable depth, thickness and wall clearance. The example uses 2 mm depth, 1.2 mm thickness and 0.25 mm clearance. The lid prints exterior-face-down with its lip up. Cutouts may reach the top rim and can be obstructed by the lip; board heights are not modeled. Placement and collision checks live in `validation.py`, called from the Pydantic model validator; shared calculations live in `layout.py`.
- Enclosure geometry tests require OpenSCAD; the complete project suite cannot collect without the BOSL2 submodule (`lib/BOSL2/rounding.scad`). The combined CLI was exercised with `--no-show`; 118 focused tests passed. Actual OS viewer launch was not verified. The user reported a successful enclosure print.
- Registration validation conservatively rejects some physically clear mounts near bosses and narrow enclosures where clearance-expanded bosses could split the lip into islands. The configured clearance and physical fit require a calibration print.\n