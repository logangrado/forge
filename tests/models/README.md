# Current-model STL baselines

Run `uv run pytest -q tests/models/test_references.py tests/models/test_stl_equal.py`.
Update references only deliberately, after reviewing the geometry change and recording
its reason in the commit: `uv run python -m tests.models.reference_cases`. This
command overwrites every reference; tests themselves write only to pytest temporary
directories. OpenSCAD and the pinned BOSL2 submodule are required. All dimensions
are millimetres; files retain the builders' coordinates, without alignment or scaling.

## Inventory

| References | Source and configuration | Orientation |
| --- | --- | --- |
| `cat_default`, `cat_long_arm` | `cat_bowl_arm.build(Params())`; long arm sets `arm_nub_center_x=62` | Existing combined export, including the nub below Z=0. Source says print the nub separately, but exposes only the combined output; separate print-ready nub and arm are not baselined. |
| `enclosure_box`, `enclosure_lid` | `build_box` / `build_lid`, `config/air_exchanger.yaml` | Existing export: box bottom at Z=0; lid flat at Z=0. |
| `enclosure_box_chamfered` | Same YAML, edges changed from rounded to chamfered (size 2 mm) | Existing box coordinates. |
| `enclosure_lid_unregistered` | Same YAML, lid registration removed | Existing lid coordinates. |
| `window_housing`, `window_panel`, `window_bracket`, `window_foot`, `window_coupling` | Corresponding individual builders with default `Config` | Housing at its builder origin; panel flat at Z=0; bracket and foot use their explicit print builders, not assembly builders; coupling upright. One foot is printed twice for the two assembly instances. |
| `window_coupling_clearance` | `build_coupling`, motor clearance 0.4 instead of 0.2 mm | Same coupling coordinates. |

The current window assembly builder returns six assembled shapes, not print-oriented
outputs; these tests intentionally use the five individual print builders instead.
Cat and enclosure use the existing OpenSCAD renderer with `$fn=64`; window parts use
build123d STL export with linear tolerance 0.01 mm and angular tolerance 0.1 rad.

## Comparison and limits

`assert_stl_equal` reads meshes using OpenCascade, checks finite coordinates,
nondegenerate faces and closed two-face edge incidence after rounding vertex
coordinates to 0.00001 mm (needed for build123d export seams). It also checks
build123d source solids for validity before export. This is not a complete
self-intersection or orientation test of an arbitrary mesh.

For each direction, the metric takes all vertices and all triangle centroids of
the source and calculates each one's exact nearest distance to any triangle on the
other surface. A centroid spatial index and enclosing radii prune candidates without
changing the result. The maximum of both directions must be <= 0.02 mm. The tests
verify equivalent retriangulation including the actual window foot, translated
geometry, additions, removals, holes and invalid/empty/open inputs, and detect the
actual coupling clearance change (measured maximum 0.227528 mm here). Independent
rebuilds of all references on this environment passed at this tolerance.

This is a deterministic **finite sample**, not a Hausdorff-distance proof: there is
no maximum sample spacing, so a narrow feature between vertices and centroids of
large triangles can be missed. Closely spaced changes below tolerance can also be
missed. The tolerance covers normal tessellation/export numerical variation, not a
license to replace baselines; investigate failures rather than relax it. Cross-version
OpenSCAD/OpenCascade differences and very different curved tessellations are not
validated. Reference updates and migration differences require separate review.

The legacy v1 window-controller tests refer to deleted modules and fail collection;
four v2 ear-fillet tests are known pre-existing failures. Neither is suppressed by
this suite.
