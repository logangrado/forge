# Window controller: bench-only prototype

## Scope and assumptions

Bench test only, disconnected from the window and with the motor shaft guarded. The window is not an emergency exit. The proposed parts are an ESP32-C3 Supermini, generic L298N module, 12 V worm-gear motor (10 rpm no-load, 10 kg·cm stated load), two magnetic reed contacts, a pushbutton, and ESPHome/Home Assistant (HA). The bench firmware is in `esphome/window-controller-bench.yaml`; [Fit gauges](window-controller-fit-gauges.md), a [provisional coupling](window-controller-coupling.md), and a [provisional motor mount](window-controller-motor-mount.md) are available; their fit and mechanical safety remain unverified. No unattended operation or installation is approved by this document; software, Wi-Fi, and reed contacts are not safety-rated safeguards.

12 V 1 A supplies are on hand, but their suitability is unverified. The motor's stall/start current, actual supply performance, module revision, reed contact configuration, travel forces and actual window geometry are unknown. A larger supply may be needed; do not select a supply size until startup/stall current and driver suitability are verified. The motor's stated load torque is not a stall-current rating. Do not connect the motor until the actual supply, fuse, wiring and driver are verified for the measured currents and thermal conditions. The L298N's voltage drop and heat may make it unsuitable; a module's advertised current is not proof of continuous or startup capability.

## Bench wiring

Identify pins from the **actual board schematics and markings**, not a generic Supermini or L298N picture. Power off before changing wiring. Check GPIO availability, boot strapping and input/output capabilities for the exact C3 board; choose pins that remain safe during reset and boot. Do not assume 5 V tolerance on ESP GPIO.

```text
  12 V SUPPLY
  + ───── fuse ─── motor disconnect ───── L298N +12V
  - ───────────────────────────────────── L298N GND
  │                                           │
  │        ESP32-C3                           │
  └──────── GND ──────────────────────────────┘
           GPIO 6 ─────────────────────── L298N IN1
           GPIO 7 ─────────────────────── L298N IN2
           GPIO 5 ─────────────────────── L298N ENA
                    │
                 12 kΩ
                 pull-down
                    │
                   GND

  L298N OUT1 ─────────── MOTOR ─────────── L298N OUT2

  ESP32 GPIO 0 ───────── REED SWITCH ───── ESP32 GND
                 │
               12 kΩ
                 │
             ESP32 3.3 V

  ESP32 GPIO 10 ───────── BUTTON (normally open) ── ESP32 GND
                  │
                12 kΩ
                  │
              ESP32 3.3 V
```

The selected GPIO assignments are 5 for ENA, 6 for IN1, 7 for IN2, 0 for the closed reed, and 10 for the local button. Verify them against the exact board before powering it. Power the ESP separately as described below; this diagram does not show its power connection or the driver's logic supply.

- Connect a current-limited 12 V bench supply through a suitably rated fuse and a readily accessible, latching **motor-power disconnect** to the L298N motor supply and ground. Select the fuse and wire ratings after measuring startup/current under representative loads; a fuse is fire protection, not pinch protection. The disconnect must physically remove motor power independently of the ESP and HA. Verify its operation under load and avoid exposed terminals.
- Power the ESP from a separate 12 V-to-5 V buck converter: connect its input across the 12 V supply, its 5 V output to the ESP's documented 5 V input, and its output ground to ESP GND. Verify the buck output with a meter before connecting the ESP. Verify actual board input requirements first; never put 12 V on the ESP or any GPIO. Common the ESP, driver logic and motor supply grounds. Do not backfeed an onboard regulator or USB; check the actual board before connecting USB and external power together.
- Identify the L298N logic supply, motor supply, ground, one channel's IN1/IN2, enable (ENA) and OUT1/OUT2 from the actual module. Verify its logic supply and input thresholds accept 3.3 V GPIO as a valid high across operating conditions. If not verified, use a properly rated level interface or another driver; do not connect 5 V logic outputs to ESP inputs. Check the onboard regulator and jumper arrangement against the module schematic; on some modules the 5 V terminal is a regulator output, but on others or with different jumpers it may be an input. Do not assume its function or use it to power the ESP without verifying the board and regulator capacity. Never rely on the motor supply alone to power ESP logic.
- Connect the motor only across that channel's OUT1/OUT2. Wire two suitable ESP output GPIOs to IN1/IN2 and another to ENA. Remove the ENA always-on jumper if fitted. Connect a 12 kΩ pull-down resistor from ENA to driver ground so the bridge is disabled when the ESP is unpowered, resetting or high impedance; confirm the module's own circuitry does not override it. Verify with a meter and unloaded output before attaching the motor. Keep the independent motor-power disconnect accessible even with this enable control.
- Connect the closed reed between GPIO 0 and ground, with a 12 kΩ pull-up from GPIO 0 to the ESP's 3.3 V pin. Connect an optional second reed between a suitable ESP input and ground, with a verified 3.3 V pull-up (internal if supported, otherwise external). Connect a normally-open momentary button between GPIO 10 and ground, with an external 12 kΩ pull-up to ESP 3.3 V. Use the closed reed COM–NC pair: verify electrically closed to ground with the magnet away (window open), and electrically open with the magnet at the closed position. Verify the optional contact separately with a meter. Label one reed **closed** and arrange its magnet to indicate closure. The second reed is optional: use it as an open travel limit only if there is a practical location for it. Keep sensor wiring away from motor leads. A simple two-wire contact cannot reliably distinguish all broken-wire, short and stuck-contact faults.

Before energizing, check polarity, continuity, absence of shorts and all supply voltages. With motor power disconnected, verify ENA is low at power-up, reset, ESP power loss and reconnect, and that logic power cannot energize the motor. Test the hardware disconnect as well. Do not proceed if any startup state is uncertain.

## Bench firmware and limits

The configuration is for the assignments above, one COM–NC closed-position reed, the normally-open local button, and no open reed. Confirm polarity and direction with motor power disconnected; GPIO7 high is the assumed open direction. Swap motor leads with power off if the actual direction is reversed. The generic ESP32-C3 board definition still requires verification against the actual board. The external ENA pull-down is essential during reset and loss of ESP power; firmware alone cannot guarantee the bridge is disabled then.

Create the git-ignored `esphome/secrets.yaml` locally with the following keys; do not commit credentials:

```yaml
wifi_ssid: "YOUR_WIFI_SSID"
wifi_password: "YOUR_WIFI_PASSWORD"
```

Run `esphome config esphome/window-controller-bench.yaml` and flash using the normal ESPHome USB procedure for the actual board. The configuration has no OTA update or API encryption configured; use a trusted isolated bench network. Do not connect USB and external power together without verifying the board. Do not expose this device to an untrusted network.

HA offers open, close and stop. Each request cancels prior motion, disables ENA and clears direction; an accepted open or close then waits one second before enabling. This deadtime is provisional, not a measured stopping time. Open runs for 10 seconds, not a measured open limit. Only one open request is accepted until a close cycle completes by reed run-on or timeout, even if opening was stopped during the delay or early. Boot resets this restriction and permits an open request without moving automatically; it is not restart protection.

A close request is rejected if the reed indicates closed at the request or after the start delay. Otherwise, close runs for at most 15 seconds from enable, including the post-reed time. The first reed activation while closing starts a one-second run-on; if that run-on completes before the 15-second limit, it stops and permits another open request. If the close timeout occurs first, it cancels any run-on and also permits another open request; it does not confirm physical closure. Brief contact bounce does not restart the one-second timer. A user stop, reversal, or reed active before motion does not complete a close cycle or permit another open. Stop and reversal cancel pending starts and the post-reed callback. The nonlatching Close timeout diagnostic is set on timeout and cleared by the next accepted close request or reboot; it never blocks motion. Inspect the setup before any further command. There is no automatic retry or resume.

The local button is debounced for 30 ms on both press and release. From reset, the first accepted press requests open; subsequent presses follow open → stop → close → stop. A press during the one-second start delay counts as stop and cancels that pending start. A held button does not repeat; a button held at boot must be released before a press can operate it. Boot never starts motion.

The cycle tracks accepted direction requests, not physical position. After any stop, including an open timer or reed stop, the next local press requests the opposite direction from the last accepted request; it does not require an extra stop press. HA open and close requests update that same next direction when accepted, and HA stop leaves it unchanged. A blocked request does not advance the cycle. If the reed activates during the close delay, the pending close is canceled, the next local request is open, but the open restriction remains until a subsequent completed close cycle. A close timeout leaves open next and clears the open restriction. Reset clears the cycle and restriction without starting motion.

The cover reports an assumed time-based position, not a measurement: 100% means the configured 10-second opening, not necessarily physically fully open. Starting from a known estimate, enabled motor time adds or subtracts position at 10 seconds per full range in either direction, clamped to 0–100%; stops and reversals retain the estimate. The one-second start delay does not count. A reed ON event immediately sets 0%, including during the closing run-on; while that run-on continues the estimate stays at 0%. The reed may remain ON while opening, but only its activation event resets the estimate. At boot the position is unknown until a reed indication establishes 0%; motion from an unknown position remains unknown. ESPHome sends an unknown value as NaN; its display in HA has not been verified and the cover label may be misleading. The Position confidence diagnostic distinguishes unknown, time-based estimate and reed indication, none of which establishes physical truth. HA open, close and stop retain the behavior above; partial position requests are unsupported and ignored, not executed as partial travel. **Do not interpret the cover position or label as physical truth**. GPIO0 HIGH means the contact is electrically open: either the magnet indicates closed or the wire/contact is disconnected. A disconnect while closing is indistinguishable from closure: the controller starts the one-second run-on and counts a close if it completes before the timeout; this is **not fail-safe** or sensor-connected detection. A short to ground looks like the window is open and can cause a close timeout. Inspect and manually verify the reed and wiring, including release, before every supervised run. Repeated open/close-timeout cycles can accumulate open-direction travel if closing did not fully return the mechanism, causing overtravel, damage or injury; timeout is not proof of closure. Neither timeout nor reed detects obstruction or prevents pinch injury.

The `10000.0f` value in the position calculation sets the full-range estimate time in milliseconds; the open maximum is a separate `10s` script delay. Keep them in sync when tuning. The 15 s total close, 1 s post-reed run-on and 1 s direction deadtime are provisional constants in the scripts. Tune only after supervised measurements across load and supply variation; the run-on must fit inside the total close limit and must not drive into a hard stop. Contact bounce is not filtered: the first HIGH starts the run-on, even if transient, and subsequent edges cannot extend it. This can stop early or falsely count closure; verify the contact and wiring on the bench.

Boot/reset disables outputs in firmware and never restores motion. Wi-Fi/API reboot timeouts are disabled: network loss does **not** stop an active command, which continues until its local timer or reed stop; HA stop is unavailable while disconnected. A stalled firmware loop, power transients, contact faults and driver faults are not covered. The independent physical motor-power disconnect is required and must be reachable throughout testing. The one-second interlock and software timers are not safety protection.

The fuse is **not yet present**. Select and install a suitable fuse and verified wiring before applying motor power; keep the motor supply physically disconnected throughout initial logic tests. Do not connect the motor until supply, driver, fuse and current/thermal suitability have been verified as described above.

## Staged tests and decisions before any window use

1. With power off, identify the actual board pinouts, jumper/regulator behavior, contact types and motor wiring. Measure supply voltage and current limit; obtain motor current specifications or measure startup and running current safely with suitable equipment and a current-limited supply; establish stall current from a reliable specification or a suitably rated, professionally controlled test. Do not deliberately stall an inadequately rated driver or supply. Select appropriately rated supply, fuse, wires, buck and driver using measurements and manufacturer data, including thermal margin.
2. With motor disconnected, verify 3.3 V logic levels, common ground, enable pull-down, both direction states, boot/reset/power-loss behavior and physical disconnect. Verify the closed reed at both states and with disconnected and shorted wiring. Exercise HA open, close, stop, repeated and reversing commands during the one-second delay and during motion; confirm no canceled command re-enables ENA. Exercise local button presses during both start delays and motion, held at boot and held continuously, and interleaved with HA commands; check automatic stops, blocked requests, timeout diagnostics and the documented next direction. Check unknown position after boot with reed OFF, reed ON at boot and while stationary, estimate progression in both directions, partial stops and reversals, and ignored partial HA position requests. Check immediate 0% at reed activation during closing and throughout run-on, and verify opening while the reed remains ON advances from 0%. Check close with the reed already active and during the delay, reed activation while closing, and the 10 s open and 15 s close timeouts. Activate the reed with less than one second remaining on the close timer and verify the timeout cancels the run-on and permits another open. Verify a timeout without reed activation also permits another open, while an interrupted close, a close blocked by an active reed, and a close canceled during its start delay leave repeated opening blocked. Verify a completed post-reed run-on permits another open and the timeout diagnostic does not itself lock out motion. Check that stopping or restarting a close before its timeout does not clear the restriction, and that timeout itself starts no motion. Reset and power-cycle during each phase and verify there is no automatic motion and an initial open is permitted.
   With motor power disconnected, separately interrupt Wi-Fi and the HA API connection during open and close operation, then restore each connection both before and after the local stop. Observe ENA and direction outputs: loss must not stop the active command, the open timer or close timer/reed must stop it locally, and reconnection must not restart it. For close, test both reed activation and timeout while disconnected; verify timeout remains diagnostic only and reconnection never starts motion.
3. Secure and guard the unloaded motor. Under supervision, test each direction briefly at current limit, stop and disconnect; measure running/start current, voltage drop and driver temperature. Test stop-before-reverse and determine a conservative stopping delay. Stop on abnormal heat, current or motion.
4. Use a guarded representative test load and manually actuated contacts, not the window. Exercise HA commands, close reed stop, both timed stops, reset/power loss during motion and deliberate recovery. Test a missing or stuck contact and note which faults cannot be detected. Measure travel times in both directions over repeated runs and supply/load variation; choose conservative limits without driving into a hard stop.
5. Before proposing window mounting, measure casement travel, required force/torque, backlash, overtravel and pinch points; select a mechanically secure coupling and independent travel limits and pinch/obstruction protection. Determine how to manually release or operate the worm drive after power loss. Reassess driver, power and mechanical ratings under real load, and verify safeguards independently. These decisions and a separate reviewed installation plan are required; this bench design is not authorization for unattended or real-window use.

## Sources and verification limits

The component list, motor markings and operating intent come from the approved task and user brief, not verified datasheets. No specific C3 pinout, L298N module schematic, supply rating or reed specification was supplied. Consult the exact board/module schematics, ESP32-C3 electrical datasheet, motor and contact data, and supply/fuse manufacturer ratings before wiring. This is a design proposal: electrical behavior, timing, thermal performance, fault detection and mechanical safety have not been tested.
