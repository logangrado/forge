# Window controller v2 openings

Coordinates are millimetres in the assembled housing: X is across the width
(+X is right), Y runs from the tall rear wall toward the short front wall, and
Z is height above the floor. The defaults in `openings` are:

- DC jack: +X face, centre (Y=27, Z=15), 8 mm through-hole, 10 mm
  nominal outside diameter.
- Button: −X face, centre (Y=18, Z=22), 12 mm through-hole, 18 mm
  nominal outside diameter.
- Shared motor and reed wiring: +X seam, centre t=28 mm measured along
  the slope from the rear seam. The opening is 10 mm along the slope and
  5 mm perpendicular below it, entirely in the housing; the panel is uncut.
  At the default 45° slope its seam centre is (Y=19.80, Z=45.20).

The hardware footprints must clear the floor, end walls, corners, sloped
seam, reinforced pads (including the straight-sided panel-boss webs) and the
modeled board and standoffs. The seam opening
must clear the end walls, pads and a nominal 9 mm panel-fastener washer zone.
The footprints are nominal hardware outside diameters, **not verified washer
diameters**. The validation assumes a 9 mm washer zone; measure actual
washers and confirm their access before manufacture.

The side walls remain 3 mm thick at the bores by default; no boss is added.
The housing notch cutter crosses the side wall into the cavity. Its 5 mm is
normal to the sloping seam, not vertical height, so it is a side-facing
passage rather than a hole normal to the panel. Confirm cable bundle fit,
strain relief and weather sealing. Hardware body lengths, nuts, insertion
tools, electrical components and wiring are not modeled: confirm internal
and external access with the actual parts. Changed housing or fastener
dimensions may require moving or resizing the openings; infeasible modeled
placements are rejected rather than silently cutting reinforcement.
