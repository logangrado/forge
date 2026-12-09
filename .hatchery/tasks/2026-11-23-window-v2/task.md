# Task: window-v2

**Status**: complete
**Branch**: main
**Created**: 2026-11-23

## Summary

- Migrated Forge models from SolidPython/OpenSCAD to build123d and removed the legacy backend, commands and BOSL2 dependency. Models expose a Pydantic `Config`, named print-oriented parts and assembly placements. Shared geometry and tooling remain under `src/forge/`; projects and model tests live under `projects/` and `tests/models/`.
- `uv run forge build MODEL [CONFIG]` exports STLs; `-w` also opens the live viewer and rebuilds on source/config changes. `uv run forge snapshot` provides agent-oriented headless standard and arbitrary views. Output handling protects unrelated files; snapshot overwrite requires an explicit flag.
- Checked-in reference STLs preserve legacy model geometry. Numerical comparisons sample both surfaces in millimetres; they are not a proof of exact equality and can miss narrow features. Reference candidates are generated separately for deliberate review, never rewritten by normal tests. Cat-bowl arm and spacing nub are separate printable parts whose assembled union matches the legacy reference.
- The window-controller project includes a rendered assembly, ESPHome firmware and shelf-position variants. The user confirms the device has been printed, assembled and works. The README links all projects and describes the current build workflow.
- The user reports opening-failure detection using contact release. In the checked-in firmware, the `open_motor` action appears to use a timed stop and `closed_reed` has no release handler; reconcile the deployed firmware with the repository before claiming that specific behavior. Current-sense monitoring is not established as pinch protection by the repository.
- Final migration suite: **690 passed, four pre-existing window-controller ear-root fillet tests failed**. The failures remain in `tests/models/window_controller/test_build.py`; Ruff passes. The portfolio/dependency follow-up passed 44 focused tests and offline lock verification. Live-viewer and snapshot operation on macOS remain unverified in the Linux container.
- Direct dependencies include PyYAML, NumPy, SciPy and Pillow. A pattern-based scan of tracked files and blobs reachable from HEAD found no credential matches; this does not cover untracked files, other refs or unrecognized secret formats. Preserve the unrelated untracked `src/forge/models/cat_bowl_arm/cat_bowl_arm_pics/.DS_Store`.
