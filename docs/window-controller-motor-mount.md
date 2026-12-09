# Window motor positioning mount

> Historical v1 design: the commands and models below have been removed. See the [current project guide](../projects/window-controller/README.md).

This is a provisional PETG **unpowered positioning-only** stand, not a torque
restraint or a safe powered installation. Keep motor power disconnected; do
not connect a coupling or operate the window with this stand. Stability, fit,
fastener access and printing have not been physically verified.

## Geometry and measurements

The base underside is the sill plane, Z=0. The crank points into the room at
30° above horizontal; the plate normal/shaft opening points in that direction
(negative Y). The motor sits on the roomward, negative-Y side of the plate,
with its shaft pointing down toward positive Y through the plate. X is across the sill; in the plate plane,
positive local Y points upward and toward positive Y. The four clearance holes
are 18.25 mm apart across X and 32.5 mm along local Y. Screws enter from the
positive-Y side through the plate into the motor's threaded holes. The side
ribs are on the windowward side of the plate, leaving the motor-side face
clear in the model. The motor body envelope is unknown, so body clearance,
tool access and screw head
clearance against the actual crank and surroundings are unverified.

**36 mm is the crank TIP center above the sill, not the motor face axis
height.** `face_axis_height` is the shaft-axis height at the motor contact
plane (the negative-Y plate face), including plate thickness. The default
height of 48 mm is only a placeholder: if the
motor face is a distance D from the crank tip along the axis toward the room,
the aligned face axis height is approximately 36 + D × sin(30°). Measure D
and the actual angle for the intended arrangement. The model does not include
the crank, motor, or a coupling and does not determine their separation.

The photos show an offset shaft and raised features on the motor face. The
shaft offset (0 across, -8 mm along the plate from the hole-grid center), 12 mm
shaft opening, plate size, rib and base sizes are trial values, not measured
motor dimensions. The plate contacts the raised mounting bosses, but the
bearing, oblong feature, corner screws and any other protrusions may collide
with it. Measure their sizes and heights relative to the boss contact plane;
check that the shaft opening clears the bearing and shaft, and modify the
plate or use appropriate spacers if needed. Spacers change the face location
and required screw length. Verify screw engagement and avoid bottoming screws
in the motor. Measure the motor body envelope, shaft projection, crank housing,
sill depth and nearby obstacles; this stand does not model their clearance.

Measure the shaft center relative to the center of the four-hole rectangle in
both plate directions, and check the grid orientation against the motor before
setting `shaft_offset_x` and `shaft_offset_y`. Measure the crank-tip position
and angle with respect to the sill and the desired face-to-tip axial gap.
Adjust `face_axis_height`, `angle`, offsets, clearances, hole spacing and base
and plate dimensions in `Params`; the CLI uses defaults. The parameters do
not automatically enforce valid or printable combinations: check the rendered
geometry after every change, especially hole edge margins, rib overlap and
interference. The default shaft hole is a clearance hole, not a coupling.

## Render and trial

```sh
uv run forge render window_motor_mount --no-show
uv run forge preview window_motor_mount
uv run pytest tests/models/test_window_motor_mount.py
```

Outputs are under `build/window_motor_mount/`. Print with the broad base on
the bed in PETG; inspect a slicer preview for overhangs, bridging, and any
supports needed under the inclined plate or holes. Remove supports and
first-layer bulge, then check dimensions and hole paths. This geometry has not
been test printed. With power disconnected, fasten the motor without forcing
it, check all face and tool clearances, and compare the shaft axis with the
crank axis without engaging them. Re-measure and revise before another trial.
