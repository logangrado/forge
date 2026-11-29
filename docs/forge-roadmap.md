# Forge roadmap

## Desired end state

- `src/forge/models/` contains reusable, config-driven build123d models. Shared geometry utilities and build/render tooling live elsewhere under `src/forge/`. All models use build123d; SolidPython/OpenSCAD is retired.
- `projects/` contains one directory per project, with its README, any project-specific model configuration, pictures and, where relevant, ESPHome firmware. A project selects and configures reusable models and is an entry point for the tools.
- `tests/models/` contains a small set of integration tests for each completed model, covering representative parts and a few configuration variations. Checked-in reference STLs are compared numerically with rendered geometry, using a documented tolerance rather than byte or image equality. Compare surfaces in both directions to detect missing and extra geometry, and check solid validity. Reference updates are deliberate and reviewable.

## Toolchain

All tools use the same project configuration and model definitions:

- **Live preview:** interactive assembled view for the user, with rebuilds on changes.
- **STL export:** generate individually named parts in their intended print orientations, distinct from their assembled placements.
- **Headless views:** render STLs to PNGs for agent inspection, with isometric and axis-aligned views, arbitrary camera position and target, and individual-part selection. Visible edges and distinct part colors should make features and joins easy to inspect.

## Steps

1. Define the project and model contract: configuration, named parts, assembly placement and print orientation. Apply it to the window-controller project without losing its current behavior.
2. Unify live preview and add reproducible STL export using that contract.
3. Add headless image rendering for exported STLs, including standard and arbitrary views; verify it works on macOS and in the agent container.
4. Implement tolerance-based reference STL comparison and establish a few representative window-controller integration fixtures. Document how references are reviewed and updated.
5. Convert remaining SolidPython/OpenSCAD models to build123d, add representative references as models are completed, and remove the old backend and dependencies once nothing relies on them.
