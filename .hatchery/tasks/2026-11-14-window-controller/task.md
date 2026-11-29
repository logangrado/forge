# Task: window-controller

**Status**: in-progress
**Branch**: hatchery/window-controller
**Created**: 2026-11-14 12:25

## Objective

Design a bench prototype for an ESP32-controlled casement window motor and provide an ESPHome configuration.

## Agreed Plan

1. Verify the actual DRV8876 breakout pinout, operating mode, current-sense circuit and current-limit reference against manufacturer documentation and the supplied board listing.
2. Design separate v2 wiring and select a suitable ESP32-C3 ADC input; retain the L298N configuration.
3. Create separate ESPHome v2 preserving button, reed, timing and position behavior, initially reporting current; calibrate before any jam threshold.
4. Validate configuration and document supervised tests. For the user's motor-disconnected-from-window prototype, temporarily remove the reed from v2 and use timed closing only.
5. Reduce cover text logging to about once per second without slowing Home Assistant state updates; increase current/voltage samples to 10 Hz for calibration.
6. Restore GPIO1 reed and prior reed-triggered 1-second run-on within the 15-second close limit; swap CS ADC to GPIO0 and document that disconnect reads closed.
7. For both directions, use a rolling average of five CS samples at 10 ms intervals for an experimental stop threshold: 1.0 V for the first second after enable, 0.5 V afterward. Report threshold stops, preserve existing reed/timer stops, and validate.
8. In v2.1, expose tuning values as substitutions immediately above globals, restore the original startup voltage threshold, and validate configuration and compile.
9. Remove v2.1 repeated-opening lockout while preserving per-run timeouts, reed block on close, manual stop and alternating button direction; no auto reversal after voltage stop. Validate.

## Progress Log

- Removed v2.1 repeated-open lockout per user approval: a voltage-stopped close can be followed by opening; per-run timers, reed gating, alternating button direction and manual stops remain. ESPHome 2026.10.2 config/compile passed; behavior not hardware-tested. Repeated opens may reach the open hard stop.

- Removed the uncalibrated current estimate entity and scaling substitution from v2.1; voltage sampling and thresholds are unchanged. ESPHome 2026.10.2 configuration validation passed.

- v2.1 tuning parameters are now substitutions immediately before globals. Restored startup-threshold behavior: 1.0 V from first averaged sample for 1000 ms, then 0.5 V. Default and alternate substitution values passed ESPHome 2026.10.2 config and compile; runtime remains unverified. User will adjust startup threshold.

- Removed redundant `adc10` debug output from v2.1 at user request. Raw 10 ms cutoff sampling and throttled sensor publishing remain unchanged; ESPHome 2026.10.2 configuration validated.

- User confirmed v2.1 startup tripped at an averaged 2.385 V. Changed v2.1 to skip voltage cutoff for configurable `startup_grace_ms` (1000 ms), then stop at a 0.5 V five-sample average; other stops remain active. ESPHome 2026.10.2 compile passed; runtime and 2026.11.0 unverified.

- User reports the experimental voltage cutoff is not working and copied it to untracked `esphome/window-controller-bench-v2.1.yaml`. Restored v2 sketch and its guide to the version before the cutoff; v2 has no voltage-based shutoff. ESPHome 2026.10.2 config validation passed; reason for v2.1 failure is not yet known.

- User manually triggered reed near the end of a window-connected close; motor reached the hard stop. Recorded 0.587 V before reed and 1.298 V near shutoff; logs alone cannot establish peak or precise timing. Reed is not installed on window. Added experimental rolling-average voltage cutoff at user request; ESPHome 2026.10.2 compile passed, but runtime behavior is untested and independent review was declined. Not pinch protection; ADC is unprotected.

- User has DRV8876 breakout, product https://www.amazon.com/dp/B0GXNLPH2N. Supplied board schematic appears to show 0 Ω from VREF to ground; actual board must be checked before applying a reference voltage.
- TI DRV8876 Rev B specifies 3.5 A peak, 3.3 V-compatible control inputs and an analog IPROPI output; 3.5 A is not a verified continuous board rating. User measured VREF-to-GND open, SEP-to-VREF about 10 kΩ, IOE-to-GND about 20 kΩ and CS-to-GND about 2.5 kΩ with power disconnected; actual board front photo at /Users/grado/.hatchery/tasks/forge-687b07ea/window-controller/clipboard/paste-20261122T175039.png has nonstandard labels.
- User tested the unloaded motor with POE and IOE grounded and reports both directions working. Reed restored on GPIO1 with external pull-up; CS moved to GPIO0. Close has 1-second post-reed run-on within a 15-second cap; GPIO is checked after driver wake. Position logging is 1 Hz, current sampling 10 Hz, while HA position updates remain 250 ms. ESPHome config and compile passed; new runtime behavior remains unverified.
- IOE and POE grounded: user reports unloaded motor works in both directions. User requested quieter position logs and faster current sampling for calibration.
- Draft `esphome/window-controller-bench-v2.yaml` and conditional `docs/window-controller-bench-v2.md` added; ESPHome 2026.10.2 config and compile passed. Actual pin mapping, nSLEEP reset behavior, fixed-off-time IMODE, VREF/reference design, ADC safety and current calibration remain unverified; no motor power until resolved. Hardware and runtime behavior not tested.

## Summary

- See `docs/window-controller-bench.md` for wiring, safety limitations and staged tests, and `esphome/window-controller-bench.yaml` for the bench configuration. Coupling and mount models are provisional; validated powered installation is deferred.
- `window_controller_body` and `window_controller_panel` implement the compact truncated-wedge housing (136 × 50 × 68.6 mm, 15 mm short wall) with no sill mounting holes; see `docs/window-controller-housing.md`. The motor shelf pattern is rotated across the housing with shaft offset and enlarged triangular gusset. User measurements place mounting holes at -9/+24 mm along the motor and -8.5/+10 mm across it relative to the shaft; the motor is approximately 78 × 32 mm. The body is 136 mm wide and its shaft position is shifted to center the asymmetric motor. The 47° angle and fit clearances are provisional; electronics mounts and powered restraint are deferred. Geometry tests and renders passed; physical fit and printability are unverified.
- `window_controller_restraint` provides a separate crossbar with two downward arms and adjustable padded feet. Following the user's measured test print, arms and horizontal projection were shortened by 5 mm each, feet and screw positions moved with them, and the 2.5 mm arm pilots were made through-holes for M3 tapping; the body has integral 10 mm wide, 4 mm thick side extensions within the 136 mm body width, starting flush at the roomward rear edge and projecting 26 mm toward the window, plus crossbar fastener holes. The assumed crank envelope overlaps the left ear by 0.5 mm in plan view; actual clearance and frame contact are unverified. See `docs/window-controller-restraint.md` for dimensions, assembly and assumptions. It is an unpowered hand-fit prototype; actual trim profile, shaft alignment, contact locations, fastener engagement, printability and restraint strength are unverified. Do not drill sill or use powered until validated.
- `window_motor_mount` is an earlier preliminary, unpowered positioning stand; see `docs/window-controller-motor-mount.md`. The 30° angle, face height, shaft offset, motor envelope and interference clearances need measurement. Its broad base is not a verified torque restraint; powered use is deferred. The separate air-exchanger branch may be useful for a later electronics enclosure, but has not been merged.
- `window_motor_fit` and `window_crank_fit` are separate PETG fit gauges; render and testing instructions are in `docs/window-controller-fit-gauges.md`. The user reports both original 0.2 mm-clearance gauges fit. Motor and crank are intended inline; future mounting may use the motor's four M3 holes.
- `window_coupling` reuses the gauge profiles in opposed 12 mm motor and 11 mm crank sockets, with a parameterized 8 mm default solid shaft-tip gap and unchanged 31 mm overall length. Its crank entrance has a 2 mm deep, 9.7 mm smooth relief leaving 9 mm of toothed engagement, and the motor end tapers from 20 to 22 mm diameter over 4 mm. The crank shaft was previously estimated at only 9 mm exposed; actual insertion and relief fit are unverified. After the motor socket rounded out, clearance was tightened to 0.1 mm per side but proved too tight in PETG with more walls. The default is restored to an adjustable 0.2 mm per side; set screws are intended to help retention, but their strength is unverified. Both ends have nominal 2.5 mm radial pilot holes for M3 tapping; motor screw meets the D-flat and crank screw may damage spline teeth. Screw lengths, tapped PETG retention, physical fit, torque capacity and powered operation remain unverified. See `docs/window-controller-coupling.md`.
- ESP32-C3 GPIO 5 drives L298N ENA, GPIO 6/7 drive IN1/IN2, and GPIO 0 reads a normally-closed reed: electrically open indicates closed or disconnected. Hardware pull-down and independent motor-power disconnect remain necessary.
- Home Assistant provides open, close and stop. Firmware open uses GPIO 7 and close uses GPIO 6 after the user reported reversed directions; hardware direction after this swap remains unverified. Opening runs for 10 seconds; closing stops one second after reed activation or at 15 seconds total, whichever is earlier. An actual close timeout permits the next open without a lockout; repeated open/timeout cycles can accumulate travel. GPIO 10 is configured for a local cycle button with a 12 kΩ external pull-up; wiring and behavior have not been verified.
- The cover reports a time-based estimate using 10 seconds of motor runtime per range in either direction; the `10000.0f` estimate duration in milliseconds and separate `10s` open delay must be kept in sync when tuning. It retains partial estimates across stops, and sets 0% on reed activation even during the closing run-on. Startup is unknown until a reed indication; HA rendering of the NaN unknown state is unverified. Position is not a measurement and 100% is the configured opening, not necessarily fully open. Network loss does not interrupt a running command. Neither timers nor reed switches provide pinch protection; never use stall as the endpoint.
- The 12 V motor is specified as 10 rpm no-load and 10 kg·cm load. Startup/stall current, driver thermal suitability, actual module pinouts, window forces, and suitability of the available 12 V 1 A supplies remain unverified. The fuse is not yet installed; keep motor power disconnected for initial logic tests and install a suitable fuse before motor use.
- ESPHome 2026.10.2 configuration validation and firmware compilation passed. Behavior is not automatically tested: the host GPIO implementation lacks controllable input. Electrical behavior, timing, fault handling, and hardware safety have not been tested.
