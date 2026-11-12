# Task: air-exchanger

**Status**: complete
**Branch**: hatchery/air-exchanger
**Created**: 2026-11-11 17:49

## Objective

Build a reusable parametric enclosure for an air exchanger control board.

## Summary

- `src/forge/enclosure/` provides validated YAML configuration and box/lid geometry. `forge enclosure CONFIG {box|lid}` exports each part; `--out-dir` chooses the destination. README documents all fields and coordinate conventions.
- Each component has a footprint, layout position, alignment, arbitrary counterclockwise rotation and local mounts. Alignment refers to the rotated footprint's bounding rectangle. The combined bounds are translated into box coordinates and expanded by padding to the inside walls; box width/depth are derived and height remains explicit. At least one component is required; old explicit width/depth fields are rejected. Component overlap and physical board fit are not validated.
- Both parts have configurable rounded or chamfered edges; the lid's box-facing perimeter remains square for wall contact. Box lid bosses project to adjoining walls; each screw axis is one boss radius from the outside edges, allowing wall and boss material to overlap. Shared axes align box pilots and lid clearance holes.
- `floor.min_material_below_pilot` protects the box bottom under board-mount and lid-boss pilot holes, not the lid's through holes. Screw lengths, pilot sizes and physical safety need calibration.
- The provisional example derives to 173 × 69.5 × 10 mm. M2 and rotated M3 board footprints are centered end-to-end with an 11 mm gap and 15 mm outside-edge margins; mounting patterns are 79 × 35.5 and 45 × 33 mm.
- `lid.registration` optionally adds a continuous inset lip following the treated interior and boss contours, with configurable depth, thickness and wall clearance. The example uses 2 mm depth, 1.2 mm thickness and 0.25 mm clearance. The lid prints exterior-face-down with its lip up. Cutouts may reach the top rim and can be obstructed by the lip; board heights are not modeled. Placement and collision checks live in `validation.py`, called from the Pydantic model validator; shared calculations live in `layout.py`.
- Enclosure tests: 284 passed before final validation tightening; 131 focused registration/config tests passed afterward. Ruff, formatting and diff checks passed. Both parts rendered and the lid preview was inspected. The full suite cannot collect without the BOSL2 submodule (`lib/BOSL2/rounding.scad`). OpenSCAD is required for enclosure geometry tests; physical fit and clearance require a test print.
- Registration validation conservatively rejects some physically clear mounts near bosses and narrow enclosures where clearance-expanded bosses could split the lip into islands. The configured clearance and physical fit require a calibration print.\n