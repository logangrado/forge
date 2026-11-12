# Task: air-exchanger

**Status**: complete
**Branch**: hatchery/air-exchanger
**Created**: 2026-11-11 17:49

## Objective

Build a reusable parametric enclosure for an air exchanger control board.

## Summary

- `src/forge/enclosure/` provides validated YAML configuration and box/lid geometry. `forge enclosure CONFIG {box|lid}` exports each part; `--out-dir` chooses the destination. README documents the fields and coordinate conventions.
- Configuration groups floor, edges, lid fastener, components and cutouts. Board mounts use component-local coordinates. Board footprints affect alignment only; board fit and collisions are not validated. Old flat configuration fields are rejected.
- Both parts have configurable rounded or chamfered edges. Four box lid bosses project to adjoining walls; each screw axis is one boss radius from the outside edges, allowing wall and boss material to overlap. Shared axes align the box pilot holes and lid clearance holes. Validation accounts for post projections and edge treatment.
- `floor.min_material_below_pilot` protects the box bottom under board-mount and lid-boss pilot holes; it does not apply to the lid's through holes. Screw lengths and pilot sizes need physical calibration.
- The provisional example is 165 × 65.5 × 10 mm. M2 and rotated M3 board footprints are centered end-to-end along X with a 7 mm gap and 13 mm outside-edge margins. Hole patterns remain 79 × 35.5 mm and 45 × 33 mm. Physical board fit and electrical safety remain unverified.
- Enclosure and renderer tests: 189 passed; Ruff, format and diff checks passed. Both parts rendered, and the long, narrow box preview was inspected. The full suite cannot collect without the BOSL2 submodule (`lib/BOSL2/rounding.scad`). OpenSCAD is required for enclosure geometry tests.
