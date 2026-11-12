# Task: air-exchanger

**Status**: complete
**Branch**: hatchery/air-exchanger
**Created**: 2026-11-11 17:49

## Objective

Build a reusable parametric enclosure for an air exchanger control board.

## Summary

- `src/forge/enclosure/` provides validated YAML configuration and box/lid geometry. `forge enclosure CONFIG {box|lid}` exports each part; `--out-dir` chooses the destination. README documents all fields and coordinate conventions.
- Each component has a footprint, layout position, alignment, arbitrary counterclockwise rotation and local mounts. Alignment refers to the rotated footprint's bounding rectangle. The combined bounds are translated into box coordinates and expanded by padding to the inside walls; box width/depth are derived and height remains explicit. At least one component is required; old explicit width/depth fields are rejected. Component overlap and physical board fit are not validated.
- Both parts have configurable rounded or chamfered edges. Box lid bosses project to adjoining walls; each screw axis is one boss radius from the outside edges, allowing wall and boss material to overlap. Shared axes align box pilots and lid clearance holes.
- `floor.min_material_below_pilot` protects the box bottom under board-mount and lid-boss pilot holes, not the lid's through holes. Screw lengths, pilot sizes and physical safety need calibration.
- The provisional example derives to 173 × 69.5 × 10 mm. M2 and rotated M3 board footprints are centered end-to-end with an 11 mm gap and 15 mm outside-edge margins; mounting patterns are 79 × 35.5 and 45 × 33 mm.
- Layout/config/CLI/renderer tests: 113 passed after final test organization; the worker's preceding OpenSCAD-backed layout/config/geometry run passed 213 tests. Ruff, formatting and diff checks passed. Both parts rendered. The full suite cannot collect without the BOSL2 submodule (`lib/BOSL2/rounding.scad`). OpenSCAD is required for enclosure geometry tests.
