# Forge: build123d migration and toolchain plan

This is a proposed implementation plan, not a description of completed work. Implement it in the stages below, reviewing each stage before starting the next. The supervising agent owns the architecture and acceptance; implementation agents receive bounded work packages. Surface material changes and dependency choices for discussion rather than silently changing the plan.

## Desired end state

```text
src/forge/
  models/                 # reusable, config-driven build123d models
  ...                     # shared geometry libraries and toolchain
tests/
  models/                 # focused model integration tests and reference STLs
  ...                     # shared-library and toolchain tests
projects/
  <project>/              # project config, README, images, optional firmware
```

- All geometry in `src/` uses build123d. Models do not depend on a particular project; a project selects and configures models.
- A project directory is an entry point for live preview, printable STL export and headless image rendering. These tools use the same configured geometry, not separate model definitions.
- Preview shows parts in their assembled positions. Export produces individually named parts in print orientation; repeated assembly instances need not produce duplicate STL files.
- A completed model has a few representative integration cases, including useful configuration variations. Tests compare generated geometry numerically with checked-in reference STLs; images are for human/agent inspection, not the primary regression oracle.
- Agents can inspect standard isometric and X/Y/Z views, choose individual parts, and request an arbitrary camera position and target. The image tool works without an interactive browser on macOS and in the agent container.

## Starting point and constraints

- `src/forge/models/window_controller/` already uses build123d. Its `build.py` returns six named **assembled** parts; the individual builders return separate geometry. Its Pydantic `Config` supplies defaults. `src/forge/boss.py` and `src/forge/support.py` are shared build123d utilities.
- `src/forge/build.py` provides the live browser viewer, directory discovery and watch mode. It currently accepts a model directory, not a project configuration. Keep existing working model-directory use during migration.
- `src/forge/models/cat_bowl_arm/`, `src/forge/enclosure/`, `src/forge/render.py` and the legacy `forge` rendering commands still use SolidPython/OpenSCAD. The enclosure has a YAML configuration and its own CLI; do not overlook it when retiring the old backend.
- `projects/window-controller/` currently contains a README, images directory and ESPHome YAML, but no project model configuration. Existing generated STLs under `build/` are ignored and are not regression references.
- Existing tests include `tests/window_controller_v2/`, `tests/models/`, `tests/enclosure/` and shared utility/tool tests. Four known window-controller ear-fillet tests fail independently of this roadmap; preserve and track them rather than deleting or disguising them.
- Do not silently break or remove a working command, configuration, model or test during migration. Retire legacy behavior only after its replacement is validated and the transition is documented.

## Proposed contracts to review

These are starting points for implementation, not a mandate to create a general plugin framework.

1. **Project definition.** Add a small project entry point that identifies the model and its validated configuration. Prefer a Python project definition initially, reusing existing Pydantic configs and avoiding a new configuration language; decide its precise filename and public shape during stage 1. It must support defaults and explicit variations such as the two window-controller shelf positions. Keep model configuration independent of the project directory.
2. **Named parts and placements.** A model exposes identifiable printable parts and enough placement information to create the assembled view from the same shapes. Each part has a stable name, print placement and one or more assembly instances with stable identifiers. Define units and coordinate conventions; do not derive print orientation by guessing from an assembled shape. A minimal typed return value is preferable to a parallel name list, but keep the public interface small.
3. **Selection.** Tools accept a project directory and optionally a part or instance; unknown names produce an actionable error. Keep existing model-directory discovery, including external paths, unless a replacement with equivalent capabilities is explicitly agreed. Clearly distinguish an STL for a printable part from an image of an assembled instance.
4. **Outputs.** Use predictable, documented paths below ignored `build/`; report every written file. Selective runs must not silently erase unrelated outputs. Specify what happens when an output already exists before implementing the commands.
5. **Regression metric.** Compare reference and generated surfaces in both directions in the same coordinate system, with deterministic tessellation and a documented tolerance in millimetres. Check both generated solid validity and reference/generated mesh validity as appropriate. A finite mesh or sampled-distance comparison can miss small features: specify its sampling/resolution limits, validate it against deliberately altered parts, and do not claim it proves exact equality.

## Work packages

### 1. Establish project and model contract

**Work**
- Inventory the current window-controller builders, coordinate systems, named assembly instances and project-specific values. Identify which shapes can be exported directly and which need explicit print transforms.
- Define the project-loading and named-part interfaces above; validate configuration through the existing Pydantic models. Provide actionable errors for missing projects, invalid configuration and duplicate or unknown names.
- Add a window-controller project definition and adapt its existing model without changing geometry or removing model-directory use. Represent the bracket, coupling and two foot instances explicitly; preserve all six existing preview positions.
- Document the project definition and how to add a model or a configuration variation. Do not build a registry or configurable framework beyond what these use cases require.

**Acceptance**
- The current window-controller assembly has the same named parts, placements and dimensions with the default config, and changing a project parameter changes the intended part.
- Public-contract tests cover a project, a non-default configuration, selection and invalid inputs. Existing viewer and model tests continue to work, aside from independently documented failures.

### 2. Connect preview and STL export

**Work**
- Route project preview through the shared contract while retaining interactive viewing, fresh rebuilds, reconnect behavior and watching the project config as well as model/shared source. Retain current explicit model-directory preview during the transition.
- Add an STL export command for a project: all printable parts or a selected part, named deterministically. Apply explicit print placements, not assembly placements; preserve the existing model builders' geometry and avoid exporting duplicate copies solely because an assembly has repeated instances.
- Expose and document tessellation settings and units. Fail clearly on invalid parts, unknown selections and failed writes. Document output paths and overwrite behavior.

**Acceptance**
- Exercise preview through the real viewer transport and confirm edits to project config and source trigger rebuilds. Run it on macOS as well as in the agent environment when available.
- Export the window-controller parts, reload the STLs and check names, non-empty geometry, dimensions and print orientation. Verify selection and error cases, and confirm preview and export reflect the same non-default config.

### 3. Add headless image views

**Work**
- Evaluate the smallest viable rendering approach for PNGs from STL meshes on both macOS and the container; report dependency, headless execution and maintenance tradeoffs before adding a dependency. Do not require OpenSCAD merely to view build123d output.
- Provide standard isometric and X/Y/Z views, arbitrary camera position and target, predictable framing, and a way to render an individual part. Define coordinate and camera conventions, background, resolution and output names. Support assembled views with distinguishable parts when the input carries placement/color information; standalone STL is a single mesh.
- Ensure output is actually inspectable: enough contrast, visible features and preferably edge definition, with no browser or physical display required. Accept paths to exported STLs as well as configured project parts without maintaining separate geometry builders.

**Acceptance**
- Generate and inspect real PNGs for a window-controller assembly and an isolated part, including an arbitrary angle that reveals an otherwise hidden feature. Check valid images, deterministic naming, invalid inputs and camera errors. Verify both target environments or explicitly record which one remains unverified.

### 4. Establish reference STL regression tests

**Work**
- Choose and document mesh comparison tooling and tolerance after measuring tessellation error and costs on representative parts; discuss any new dependency first. Compare in both directions, detect invalid/empty output, and report useful error measurements and the failing reference path.
- Define a stable fixture layout under `tests/models/`: reference STLs, case configurations and expected printable part names. Keep a few cases per completed model rather than reproducing every feature-level test.
- Add a deliberate reference-generation/update procedure with reviewable diffs and images or measurements to explain intended geometry changes. Never update references automatically as part of a passing test.
- Test the comparator itself with identical geometry triangulated differently and with controlled translations, missing material, added material, holes and invalid/empty meshes. Establish which minimum feature sizes and differences the selected approach can reliably detect.
- Add representative window-controller part references and a small number of meaningful configuration variations. Retain important existing behavioral tests until their coverage is intentionally replaced; keep the known ear failures visible.

**Acceptance**
- Tests pass when geometry is equivalent within the documented tolerance and fail for representative unintended changes in either direction. Running the suite does not rewrite references. References and test configuration can be understood and regenerated by another agent.

### 5. Migrate the remaining OpenSCAD models

**Work**
- Inventory each remaining OpenSCAD model, shared library and command, including the cat-bowl arm and parameterized enclosure. Identify source assets, supported configs, output geometry and existing tests before changing them.
- Convert one model at a time to the common build123d contract. For the enclosure, preserve its configuration and box/lid behavior or explicitly agree on a migration path; do not assume a window-controller-specific project structure covers it.
- Compare representative old and new outputs numerically and visually; investigate meaningful differences rather than blindly updating references. Add a few reference cases when each converted model is complete and document any intentionally changed behavior.
- Once every supported workflow has a verified replacement, remove obsolete SolidPython/OpenSCAD code, commands and dependencies; update documentation and tests. Preserve history in git rather than maintaining duplicate backends indefinitely.

**Acceptance**
- Every retained model and project builds and exports via the new toolchain. No production code under `src/` requires SolidPython or OpenSCAD, and removal does not strand an existing documented configuration or workflow.

## Decisions to settle before the relevant work

- **Stage 1:** exact project definition and part/instance interface; whether project variants are named configurations or separate project files; output overwrite behavior.
- **Stage 3:** rendering backend, dependency and supported camera/edge controls, after a small proof of concept on both platforms.
- **Stage 4:** comparison algorithm, tessellation, tolerance, feature-detection limits and reference storage/update workflow, based on measured examples rather than guessed defaults.
- **Stage 5:** model-by-model compatibility and disposition of old CLI commands and enclosure YAML; agree on any intentional geometry changes before accepting them.
