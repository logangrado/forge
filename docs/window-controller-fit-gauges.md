# Window controller fit gauges

> Historical v1 design: the commands and models below have been removed. See the [current project guide](../projects/window-controller/README.md).

These are separate, 3 mm thick through-hole gauges, **not powered couplings**.
A provisional positioning-only [motor mount](window-controller-motor-mount.md)
is available; see the separate [coupling](window-controller-coupling.md).

## Render and print

From the project root, with OpenSCAD installed:

```sh
uv run forge render window_motor_fit --no-show
uv run forge render window_crank_fit --no-show
```

STLs and SCAD files are written under `build/window_motor_fit/` and
`build/window_crank_fit/`. Print each flat on either broad face, hole axis
vertical, in PETG without supports. Use a calibrated printer and remove any
first-layer bulge or stringing before testing.

## Dimensions and assumptions

All dimensions are mm. The motor opening assumes a 6 diameter D shaft, 4.5
from flat to opposite round, with a 12 long flat. The crank opening assumes
a 9.3 tip diameter, 12 equally spaced, straight rectangular teeth, 1.0
tangential width and 0.6 radial depth, with about 9 exposed length. The
photos suggest this profile but the tooth dimensions and shape are
approximate, not verified. The crank root diameter is therefore 8.1.

Both gauges default to 0.2 clearance per side/radially: the motor opening
has 6.4 round diameter and 4.9 flat-to-opposite distance; the crank has 8.5
root diameter and tooth slots 1.4 wide extending to radius 4.85. Dimensions
and clearance are adjustable in each model's `Params` defaults; edit them
before running the CLI, or call `build(Params(...))` from Python. Clearance
is an initial trial, not a guaranteed printer tolerance. The CLI uses defaults.
The coupling's motor socket defaults to the same 0.2 per-side clearance;
see the [coupling](window-controller-coupling.md) for that setting.

## Manual test

With motor power disconnected, align the D flat or crank teeth and gently
slide the matching gauge onto only the exposed shaft. Do not force it, turn
the window, or run the motor. Stop if it binds; check alignment, printed
dimensions and tooth shape, then adjust clearance or assumptions and reprint.
Record whether it slides on and off freely, any play or binding, and the
settings used. The user reports both default 0.2 mm-clearance gauges fit; print settings and
retention under load have not been verified.
