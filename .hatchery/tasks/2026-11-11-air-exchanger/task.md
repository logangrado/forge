# Task: air-exchanger

**Status**: complete
**Branch**: hatchery/air-exchanger
**Created**: 2026-11-11 17:49

## Objective

Build the first iteration of a parametric enclosure for an air exchanger control board.

## Summary

- Implemented generic enclosure configuration, validation and parametric box/lid geometry in `src/forge/enclosure/`. One YAML file defines both parts; individual mounts own their screw and pilot settings. Cutouts use wall-local anchors and uppercase alignment values.
- Added generic `forge enclosure CONFIG PART` export and the provisional `config/air_exchanger.yaml`; no air-exchanger-specific model modules. Added PyYAML, documentation and public-behavior tests. `plan.md` records the design.
- The lid uses four shared corner-boss axes and blind pilot holes; screws must be selected not to bottom out. Placement validation uses 0.01 mm clearance, with 0.5 mm boss-to-wall overlap. Build functions revalidate mutable configurations.
- Configurable `edges.style` (`ROUNDED` or `CHAMFERED`) and `edges.size` treat inside and outside box edges and both lid perimeter edges; zero size keeps square edges. The lid footprint matches the box. Projected corner bosses fill to the adjoining walls, including at zero size. A lid lip remains deferred. Example dimensions and placements are provisional; physical fit, screw calibration and electrical safety have not been verified.
- Follow-up: organized tests under `tests/enclosure/` in behavior-based classes; public-API rendered references check full box bounds and volume, a wall section, and lid volume. OpenSCAD is required rather than skipped; wall probes use default resolution for practical test times.
- Components now group board-local mounts under a box-coordinate anchor and alignment. Board width/depth only determine alignment; board fit and collisions are not checked. The old top-level `mounts` schema is rejected. Example mounting axes are unchanged; board footprints remain provisional.
- Focused enclosure and renderer tests: 175 passed; Ruff, format and diff checks passed. Both example STLs rendered: box bounds 120 × 110 × 30 mm, lid 120 × 110 × 2 mm; each had one vertex-connected component and every triangulated edge occurred twice. Full suite could not collect because the BOSL2 submodule is not initialized (`lib/BOSL2/rounding.scad` missing).
- Edge size is bounded by material thickness, lid half-thickness and strictly by interior space; clearance holes must remain on the flat lid face. Boss and edge collision validation protect supporting material. Both example parts rendered, and the box preview was visually inspected.\n- `forge enclosure --out-dir DIR` writes SCAD and STL into the supplied directory, creating parents; omitted option retains `build/<config-stem>_<part>`. Focused CLI and renderer tests: 13 passed; Ruff and formatting passed.\n- Configuration groups floor, edges and lid fastener settings into nested models; old flat fields are rejected. `floor.min_material_below_pilot` applies to board mounts and box lid-boss pilots, not lid through holes. The migrated example retains the user's 3 mm walls/floor, 4 mm lid and 2 mm edge size. README documents all fields.\n- Rotated the provisional M3 mounting pattern to 45 × 33 mm to the right of M2 and centered their board footprints along Y. Box dimensions are 122 × 109 × 30 mm, with 13 mm margins to the provisional footprint envelope. Config validation, 71 focused tests and a box render passed; the layout preview was inspected.\n