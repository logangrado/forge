# Window controller

An ESP32-C3-driven window opener: a 3d-printed housing, panel and motor mount
modeled with [build123d](https://build123d.readthedocs.io/), plus an ESPHome
firmware file. The current model is the v2 fitting prototype; see the
[repository README](../../README.md) for build and viewer instructions and for
the caveat that interface checks do not establish physical fit, strength or
safety.

- Model configuration: [`src/forge/models/window_controller/config.py`](../../src/forge/models/window_controller/config.py)
  — defaults are defined there. `uv run forge build window_controller` exports printable parts (add `-w` to
  watch and open the interactive viewer). To use a project variation, run
  `uv run forge build window_controller projects/window-controller/shelf-42.5.yaml`
  or substitute `shelf-40.yaml`. YAML values override schema defaults; the
  firmware YAML is not a model configuration.
- Firmware: [`window_controller.yaml`](window_controller.yaml) in this
  directory. It reads credentials from `secrets.yaml` via `!secret`; that
  file is intentionally not in the repository and is git-ignored.
- Current documentation: [v2 openings](../../docs/window-controller-v2-openings.md),
  [v2 perfboard mounts](../../docs/window-controller-v2-perfboard.md),
  [v2 exterior rounding](../../docs/window-controller-v2-rounding.md) and the
  [DRV8876 v2 bench note](../../docs/window-controller-bench-v2.md)
  (a supervised bench proposal only — see its own warnings).

## Photos

To be added once prints exist.

## Verified assembly instructions

To be added only after prints are physically checked; nothing here is
print- or fit-verified yet.
