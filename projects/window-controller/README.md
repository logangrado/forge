# Window controller

This project opens a casement window remotely to ventilate a 3D printer. A Home Assistant automation opens the window and starts the fan when a print begins, eliminating a trip downstairs. The controller combines an ESP and motor driver with a 3D-printed enclosure and motor mount, and integrates through ESPHome. The device has been printed, assembled and put to work.

![Rendered window controller assembly](images/assembly.png)

*Isometric render of the current model assembly, not a photograph.*

## Model and build

From the repository root, export the printable parts or open the live assembly viewer:

```sh
uv run forge build window_controller
uv run forge build window_controller -w
```

The [model configuration](../../src/forge/models/window_controller/config.py) defines defaults in millimetres and degrees. For a variation, supply [`shelf-42.5.yaml`](shelf-42.5.yaml) or [`shelf-40.yaml`](shelf-40.yaml), for example:

```sh
uv run forge build window_controller projects/window-controller/shelf-42.5.yaml
```

YAML values override schema defaults; the firmware YAML is not a model configuration. The assembly includes the housing, panel, restraint bracket, two feet and coupling. Motor and shaft dimensions in the model include estimates and provisional assumptions; check dimensions against your own hardware. See the [model and CLI guide](../../docs/model-contract.md) for output and snapshot options.

## Firmware and safety

The [ESPHome firmware](window_controller.yaml) targets an ESP32-C3 and exposes a cover for Home Assistant. It monitors current-sense voltage and stops motor operation after configured time limits; its position estimate is time-based. Wi-Fi credentials use `!secret` entries in a local `secrets.yaml`, which is git-ignored. Set the API encryption key placeholder in the YAML before use. The repository does not establish the safety of a powered window installation; test and assess any installation independently.

## Design notes

- [Openings](../../docs/window-controller-v2-openings.md)
- [Perfboard mounts](../../docs/window-controller-v2-perfboard.md)
- [Exterior rounding](../../docs/window-controller-v2-rounding.md)
- [DRV8876 bench note](../../docs/window-controller-bench-v2.md) — a supervised bench proposal; see its warnings.
