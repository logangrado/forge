# Task: window-v2

**Status**: in-progress
**Branch**: hatchery/window-v2
**Created**: 2026-11-23 21:31

## Agreed Plan

1. Establish numerical reference-STL integration tests against the existing implementations.
2. Add focused tests for existing common code.
3. Migrate models to the agreed build123d contract against unchanged references.
4. Unify preview and STL export; add agent-oriented headless image rendering.
5. Remove legacy commands and the OpenSCAD backend after replacements are validated.

See `docs/forge-roadmap.md` for work packages, acceptance criteria and decisions to resolve at each stage.

## Progress Log

- Prior work paused: user accepted the connected 1 mm support junctions; ear-root correction remains incomplete with four new ear-fillet tests failing. Preserve all prior uncommitted work.
- Added four rear-wall 5 mm M2 standoffs and configurable 88 × 51 mm board envelope with 79 × 35.5 mm pattern. Partially implemented full-width bracket and M3 pilots before worker connection failed.
- Checkpointed current work as `111d3fd` at user request: four unfinished ear-fillet tests fail, while 179 other focused tests pass. User approved 3 mm walls and local pads; panel screws remain normal to the slope.
- Thin walls, local pads, full-width bracket and openings are implemented. Jack: +X, Y=27 Z=15, 8 mm; button: −X, Y=18 Z=22, 12 mm; seam notch: +X, t=28 along slope, 10 × 5 mm centered on seam. 208 focused tests pass; four checkpoint ear-fillet tests remain failing. Awaiting visual review.
- Side-wall redesign implemented and real-geometry validated; only the four checkpoint ear-fillet cases fail in the focused suite.
- Panel fasteners now use independent 15 mm upper and 6 mm lower slope offsets. The lower clearance is checked against the trimmed, rounded panel edge; 106 focused tests pass. Four checkpoint ear-fillet tests remain unfinished. User does not use panel washers.
- Exported one-off panel variants with shelf positions 42.5 mm and 40 mm under `build/window_controller_v2/`; these outputs are git-ignored.
- Created a public-facing project page and images directory; moved the user's ESPHome YAML alongside it unchanged. No secrets file was created.
- Removed the viewer's model allowlist: model directories are discovered by path, with cwd-first bare names and fallback to `src/forge/models/`; external directories are watched too. Updated imports and documentation after the user's `window_controller` rename. 18 viewer/build tests pass; the broader focused run has 246 passes and the four known ear-fillet failures.
- Initialized pinned BOSL2 and fixed the pre-existing cat-bowl library path (`8749eae`). Stage 1 has 12 current-backend STL reference cases and a documented bidirectional sampled-surface comparator; stage 2 adds targeted common-code tests. Cat's current builder emits arm and nub together; sampling can miss narrow features and cross-version tessellation is unverified. Old v1 window-controller tests fail collection because their modules were removed previously; four ear-fillet failures also predate this work.
- Stage 3: added typed printable/assembly model contract, duplicate-key-safe YAML loading and window-controller adaptation with 40/42.5 mm configs. Independent review findings addressed; 87 contract, viewer, geometry and reference tests pass. PyYAML is installed transitively; direct dependency declaration awaits user approval.
- Migrated cat-bowl geometry to build123d with separate printable arm and spacing nub; their assembled union matches both unchanged legacy STL references within 0.003 mm. 38 cat/comparator/reference tests pass. Legacy OpenSCAD generation remains for independent baseline regeneration until final cleanup. Invalid nonpositive corner radius now raises rather than reproducing a legacy partial model.
- Enclosure now has a build123d box/lid contract with neutral defaults and existing YAML compatibility; four unchanged legacy references match. Independent review passed after a documentation correction; 153 focused enclosure, config, layout and reference tests pass.
- Stage 4 implements `forge build MODEL [CONFIG]` with named STL export, output aliases, safety checks and watch mode. Real WebSocket/source/config/reconnect tests and a Linux mid-publication rollback test pass; 16 focused CLI tests pass. Window geometry took 1.819 s and STL export 0.093 s.
- Stage 5 adds agent-oriented headless `forge snapshot` for STL files and model assemblies with standard/arbitrary orthographic views. A software depth buffer uses existing NumPy/Pillow installations; real assembly and housing PNGs were inspected, and 11 snapshot tests pass. macOS testing and direct dependency declarations remain pending.
- Stage 6 removes legacy commands, SolidPython and BOSL2, retaining config compatibility. Recovered reviewer findings by freezing 15 additional old-backend variant STLs and making reference generation produce separate review candidates. Ported model tests and project assets to the agreed directories; the four ear-fillet tests remain. 694 tests collect; focused enclosure/reference/config/CLI groups pass. Full suite and macOS remain unverified; direct-dependency approval remains pending.

## Summary

- `src/forge/models/window_controller_v2/` contains individually buildable housing, panel, bracket, foot and coupling modules with shared Pydantic configuration. `build.py` assembles six named parts for the viewer.
- Housing and panel share rounded profiles and matching corners; the lower panel face is vertical and flush with the short wall. See `docs/window-controller-v2-rounding.md` for selective radii and excluded contact surfaces.
- The gusset is 2 mm farther from the motor than v1. The shelf begins at the gusset's outer edge, is 80 mm plus gusset width, and is 35 mm tall. The shelf's upper and right vertical edges and its support junctions are rounded; mounting openings are checked against the roundovers. The modeled motor envelope projects 0.5 mm beyond the shelf's positive-X end.
- `uv run build window_controller_v2 -w` displays the assembly. Focused real-geometry tests pass; interactive visual review is pending. Avoid adding monkeypatch tests, per user request.
- The user's short-ear edit remains uncommitted in `housing.py`; preserve it.
