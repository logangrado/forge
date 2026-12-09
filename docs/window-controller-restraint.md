# Unpowered restraint fitting prototype

> Historical v1 design: the commands and models below have been removed. See the [current project guide](../projects/window-controller/README.md).

**Hand-fit only: disconnect motor power and coupling. This is not a tested torque restraint; do not use under power.** Physical fit, strength, retention, printability and damage-free contact are unverified. Never press on glass, screen, glazing or moving parts. Stop if either foot pad cannot contact solid stationary sill below the screen.

## Assumptions

Coordinates in mm: x across the window, y toward it, z up, sill top z=0. The 110 mm window-to-outer-edge sketch is interpreted as window y=76 and outer edge y=-34; trim starts y=-14. The 93.35 mm depth is interpreted as underside z=-93.35, with an 18 mm lower lip y=-34..-16. The separate 90 mm dimension is approximate and not assumed to describe the same surfaces; measure both endpoints. Body position and shaft alignment are unmeasured. The assumed 101.4 mm crank housing spans x=-58.5..42.9, y=50..76; the left extension overlaps that assumed envelope by 0.5 mm in plan view; actual clearance is unverified.

**Measured update:** the user measured the actual window with a printed U bracket. The bracket now projects 5 mm less toward the window (arms to y=-37) and its feet sit 5 mm higher than the earlier sketch implied. The trim-position envelope above (outer edge y=-34, trim from y=-14, underside z=-93.35, 18 mm lip) is historical and unverified against the real window; the reductions follow the user measurement.

The molding profile is unknown. The rail front faces at y=-31 are only 3 mm roomward of the historical assumed outer edge. Measure the entire contour, including fasteners and jaws; redesign if it projects farther. Confirm both underside contact patches are solid and accessible. This model does not establish contact with the frame, glass clearance in the real window, or alignment.

## Parts and assembly

* **Body:** reprint the housing with two integral ears at x=-68..-58 and 58..68, y=0..76, z=0..4. Each is 10 mm wide and 4 mm tall, starts flush with the roomward rear edge, joins the housing along its full 50 mm side wall, and projects 26 mm toward the window. Their ends reach the assumed window plane; verify that they contact solid stationary frame, not glass or screen, and allow for padding in the actual fit. The assumed crank housing envelope x=-58.5..42.9, y=50..76 overlaps the left ear by 0.5 mm in plan view; check its real outline and height. Bond strength and actual contact are unverified; inspect before loading. The removable sloped panel remains separate.
* **Crossbar and two arms:** one separate printed part, spanning x=-55..55 at the roomward wall and extending to y=-37. Its two downward arms are centered at x=±45 and descend to z=-85. Two M3 through-bolts and washers/nuts at x=±45, z=12 attach the crossbar to the body rear wall; M3 × 16 is a starting length for the 6 mm crossbar and 3 mm wall. For the default body, 9 mm diameter washers have full seats on both faces and their lower edges are 1.5 mm above the arms (z=6); the crossbar top is z=20 and the body slope is well above the holes. A 9 mm diameter roomward head/driver envelope and an 8 mm diameter internal nut/tool envelope clear the modeled assembly, not real trim or hands. Install nuts inside with panel removed; verify actual washer, head, nut, tool and hand clearance and screw length. No sill drilling.
* **Two identical adjustable feet:** each slides on the roomward face of an arm; use two M3 screws per foot through its slots into the 2.5 mm through-pilots at z=-70 and -80. Tap the pilots M3 after printing. An M3 × 8 screw has approximately 2 mm engagement without a washer; M3 × 10 gives approximately 4 mm. Verify engagement and retention; longer screws can protrude toward the trim. Approach screws from the room side. Each foot has nominal ±5 mm travel; retain both screws fully engaged. At nominal height the foot top is z=-92.35. Add a 4 mm compliant pad over only the solid lip area y=-34..-20 to reach z=-88.35. Pad compression and actual lip shape alter this fit.

Fit loosely, motor disconnected, and adjust each foot gently by hand; do not crush trim or bend the housing. Verify both screw paths, actual screw heads, hands, trim clearance and panel removal. Simplified geometry/tool checks do not represent the actual trim, hardware or hands.

The restraint print layout contains one bracket and two feet, not assembled. Inspect slicer supports under the raised crossbar and holes and their removal; foot and bracket printability is unverified. Check bed size and orientation before printing.

## Render and check

```sh
uv run forge render window_controller_body --no-show
uv run forge render window_controller_restraint --no-show
uv run forge preview window_controller_body
uv run forge preview window_controller_restraint
uv run pytest tests/models/test_window_controller_restraint.py tests/models/test_window_controller_housing.py
```

Outputs are under `build/`. Physical fit, load and powered use remain unverified.
