# Window controller v2 perfboard mounts

Permanent angled supports beneath the standoffs and panel screw bosses use
`forge.support.wall_support`. The angle from horizontal is configured by
`housing.support_angle` (45° by default). The reusable function accepts a
vertical wall plane whose normal points inward, and an unmodified box or a
nonvertical cylinder (its axis must not parallel the sweep direction); it returns separate support geometry.

The housing builds four rear-wall standoffs after the shell and ears, then cuts
the panel pilots and rear restraint holes. The board is a fit envelope only,
not exported geometry. Defaults are an 88 × 51 mm board with centered
79 × 35.5 mm mounting holes, its lower edge 1 mm above the floor and its
wide dimension across X. The rear wall is at y=0; bosses extend from its
inside face in +Y. Each is 5 mm long and 4.7 mm diameter with a 1.7 mm
diameter, 5 mm deep blind pilot for an M2 self-tapping screw. These dimensions
and the clearance are configurable under `perfboard`.

The board envelope must clear the floor, thin side walls, reinforced bosses, front wall and sloping
lid at the standoff tips; the bosses must also clear the reinforced bosses and restraint holes.
The rear restraint pilots are centered in the rear bosses, outside the board
projection. Check fastener access with the actual board before manufacturing.
Components, board thickness and wiring are not modeled.

The restraint crossbar spans the outside housing width. Its two 3.4 mm
clearance holes align with 2.5 mm diameter, 8 mm deep blind rear-boss pilots
for M3 self-tapping screws; pilot depth is configurable. Arms and feet align
at the outer edges independently of the screw centers. The modeled 9 mm
washer seat is tangent to the crossbar ends with the default 9 mm bosses:
use washers or heads no wider than 9 mm and verify the actual hardware fit.

The side walls are 3 mm thick by default. Four local panel bosses and two rear
restraint bosses have a configurable 9 mm diameter and extend into the walls.
The rear boss supports join the floor, without extending below it. Panel pilots remain
2.5 mm diameter and 6 mm deep along the panel normal, including on the sloped
side wall; the default boss margin provides at least 1 mm around and beyond each
pilot. Boss diameter (`pad_width`) and margin are configured under `housing`. Pilot margins,
board projection and standoff clearance are checked when building the housing.
These are nominal printed dimensions; verify screw engagement and hardware fit.

Panel fastener centers use independent slope distances `top_inset` (15 mm)
and `bottom_inset` (6 mm), with `side_inset` 5 mm from each side. At the
default 45° slope the lower centers are at x = ±63 mm, y = 45.757 mm,
z = 19.243 mm, and the upper centers are 15 mm from the rear along the
slope. The lower bosses meet the short front wall; the supports remain at 45°.
The panel models clearance holes, not screw heads. Alternate angles and panel
thicknesses may require larger insets to clear the rounded front edge; walls,
floor and openings also constrain fastener placement. Verify hardware fit before printing.
