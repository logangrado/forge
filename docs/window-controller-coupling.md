# Window controller slip-on coupling

> Historical v1 design: the commands and models below have been removed. See the [current project guide](../projects/window-controller/README.md).

A single part joins the opposed, coaxial shafts. Before installation it slips
onto both shafts with no screws, leaving clocking free; after installation the
radial M3 screws below retain it. The user reports both original 0.2
mm-clearance gauges fit their shafts; the
coupling itself has not been tested, nor its retention or torque capacity.

## Geometry and print

All dimensions are mm. The body is 31 long by default; its exterior tapers
from 20 diameter at the motor end (z=0) to 22 at z=4, staying 22 above that.
The motor D socket opens at z=0 and is 12 deep; the crank spline opens at
z=31 and is 11 deep, of which the entrance-most 2 mm (z=29 to z=31) are a
smooth 9.7 diameter circular relief instead of teeth, so toothed engagement
is reduced to 9 mm. The solid material between the socket bottoms is 8 long.
With both shaft tips bottomed, their axial separation is therefore 8; any
incomplete insertion increases it. Verify actual available shaft length,
spacing, alignment and surrounding clearances before printing or assembly.
The D flat is on negative X; the crank has 12 symmetric teeth. The spline
allows relative shaft clocking in 30° increments when engaging the coupling;
continuous adjustment is not available.

Two radial nominal 2.5 mm pilot holes for M3 screws are cut into the negative X
face, centered in each socket depth (6 mm from the motor end, 25.5 mm from the
motor end / 5.5 mm from the crank end). The printed pilots are nominal only:
they must be tapped M3 after printing. The motor hole passes through the wall
and stops at the socket center, so the screw bottoms on the shaft's D flat.
The crank hole passes through the wall and the near spline slot — the screw
may contact and damage the near spline teeth, so install carefully and inspect
after tightening — and stops 3 mm from the axis, inside the socket. Neither
hole cuts the central 8 mm gap, the opposite wall, or the opposite spline
tooth. Screw length and inserts are not specified: required length varies with
actual shaft insertion depth and is unknown — measure on the printed part and
choose screws that bottom out on the shaft, not on the far wall.

The 9.7 entrance relief matches the tooth-tip envelope (9.3 tip plus
0.2 per-side clearance), so the shaft passes the entrance without tooth
interference before reaching the teeth. The relief reduces toothed
engagement; whether the remaining 9 mm of teeth, the set screws, the relief
step's printability (roof/overhang behavior), and the fit are adequate is
unverified. The sockets reuse the tested gauge profiles. The motor socket reuses the
motor gauge profile with the same 0.2 per-side clearance (6.4 round
diameter, 4.9 flat-to-opposite), adjustable via `motor_clearance` in
`window_coupling.Params`; the crank socket reuses the crank gauge profile
with 0.2 per-side clearance (8.5 root diameter, 1.4 wide tooth slots to
radius 4.85). Matching the tested gauge clearances does not guarantee against slip. Socket
motor socket depth corresponds to the 12 mm exposed motor flat. The crank socket
is 11 mm deep despite an estimated approximately 9 mm exposed crank length;
actual shaft lengths and engagement are unverified. No two sockets overlap. Change the positive
`shaft_tip_gap` in `window_coupling.Params` and re-render/reprint to change
the solid gap, and the overall length changes by the same amount; the CLI renders defaults.

```sh
uv run forge render window_coupling --no-show
uv run pytest tests/models/test_window_coupling.py tests/models/test_window_fit_gauges.py
```

The generated SCAD and STL are under `build/window_coupling/`. Print standing
on the motor-end face, axis vertical, in PETG. The motor opening is on the
bed; the crank opening faces up. The motor socket's closed roof bridges its
opening and may need support or tuning; support removal must not change the
socket. First-layer bulge and stringing can affect fit. Printability and
actual dimensions have not been physically verified.

## Test and safety

Disconnect motor power first. Individually test each socket on its matching
shaft, aligning the D flat or teeth; do not force it. If the motor socket binds,
increase `motor_clearance` and reprint. Check insertion depth,
play, binding, and that both ends can engage at the installed spacing. Stop
and reprint if anything binds. Until the pilots are tapped and the M3 screws
fitted, neither end is locked: the coupling can slide off. After installation,
retention depends entirely on the tapped PETG threads (provisional, unverified);
do not overtighten the M3 screws — stripped threads or a cracked
wall will not be repairable, and screw retention and clamping force are
unknown. Verify thread engagement and holding on a scrap print first. Retention under vibration, transmitted
torque, strength, fatigue and powered operation are unverified; do not run it powered until a separately
validated retention and safety strategy is in place. Never rely on it for
pinch protection.
