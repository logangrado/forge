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
- Projects hold model configuration files; commands take a model and an optional config path for live preview, printable STL export and headless image rendering. These tools use the same configured geometry, not separate model definitions.
- Preview shows parts in their assembled positions. Export produces individually named parts in print orientation; repeated assembly instances need not produce duplicate STL files.
- A completed model has a few representative integration cases, including useful configuration variations. Tests compare generated geometry numerically with checked-in reference STLs; images are for human/agent inspection, not the primary regression oracle.
- A separate agent-oriented snapshot command (for example, `forge snapshot path/to/part.stl`) produces standard isometric and X/Y/Z views, individual-part views and arbitrary camera positions and targets. It runs headlessly on macOS and in the agent container; normal builds need not produce images.

## Starting point and constraints

- `src/forge/models/window_controller/` already uses build123d. Its `build.py` returns six named **assembled** parts; the individual builders return separate geometry. Its Pydantic `Config` supplies defaults. `src/forge/boss.py` and `src/forge/support.py` are shared build123d utilities.
- `src/forge/build.py` provides the live browser viewer, directory discovery and watch mode. It currently accepts a model directory but not a configuration file. Keep existing working model-directory use during migration.
- `src/forge/models/cat_bowl_arm/`, `src/forge/enclosure/`, `src/forge/render.py` and the legacy `forge` rendering commands still use SolidPython/OpenSCAD. The enclosure has a YAML configuration and its own CLI; do not overlook it when retiring the old backend.
- `projects/window-controller/` currently contains a README, images directory and ESPHome YAML, but no project model configuration. Existing generated STLs under `build/` are ignored and are not regression references.
- Existing tests include `tests/models/window_controller/`, `tests/models/`, `tests/models/enclosure/` and shared utility/tool tests. Four known window-controller ear-fillet tests fail independently of this roadmap; preserve and track them rather than deleting or disguising them.
- Do not silently break or remove a working command, configuration, model or test during migration. Retire legacy behavior only after its replacement is validated and the transition is documented.

## Proposed contracts to review

These are starting points for implementation, not a mandate to create a general plugin framework.

1. **Model and configuration.** Use `uv run forge build MODEL [CONFIG]`: the model is required; the optional YAML configuration is validated by the model's Pydantic schema, and omission uses model defaults. Projects keep their configuration files and document which model to use; no project-specific Python entry point is required. Variants can use separate YAML files.
2. **Model directory contract.** Each model directory contains a `build.py` exporting a Pydantic `Config` class with defaults and `build(config: Config) -> Model`. `Model` is a shared Forge type containing named printable parts. Each part has a stable unique name, a non-empty valid build123d `Part` in print orientation, and one or more assembly instances. Each instance has a unique name and a build123d `Location` that transforms the printable shape into its assembled position; a standalone part uses an identity placement. Dimensions are in millimetres. `config.py` and individual builders are conventional but not required. The viewer applies instance locations; STL export writes one file per printable part. Instance count indicates the number needed for the assembly. This replaces the current parallel `PART_NAMES` and assembled-shapes tuple.
3. **Selection.** Tools accept a model and optional configuration, and optionally a part or instance; unknown names produce an actionable error. Keep existing model-directory discovery, including external paths, unless a replacement with equivalent capabilities is explicitly agreed. Clearly distinguish an STL for a printable part from an image of an assembled instance.
4. **CLI and outputs.** `forge build MODEL [CONFIG]` accepts `--out-dir`, `--out` or `-o` for output location and `--watch` or `-w` for live rendering. A normal build exports STLs. Provided export is cheap enough not to disrupt iteration, watch mode updates the viewer and regenerates STLs from the same rebuild; measure this on representative models and discuss alternatives if slow. Default output is `build/<model>/<config-name>/`, using `default` when CONFIG is omitted; `--out-dir` overrides it. A successful build replaces the files it generates, reports them, and leaves unrelated outputs alone. Use temporary files so a failed build does not replace last successful STLs.
5. **Regression metric.** Each case compares one printable part and configuration against a committed reference STL in print coordinates. Compare reference and generated surfaces in both directions, with deterministic tessellation and a documented tolerance in millimetres. Report the maximum measured difference and tolerance on failure. Check both generated solid validity and reference/generated mesh validity as appropriate. A finite mesh or sampled-distance comparison can miss small features: specify its sampling/resolution limits, validate it against deliberately altered parts, and do not claim it proves exact equality.

## Work packages

The migration order is **model integration baselines first, common-code tests second, then build123d conversion**. Do not adapt geometry, remove the legacy backend, or regenerate references to make a conversion pass. Toolchain work follows the same contract and may proceed when its prerequisites are ready.

### 1. Establish integration tests against the existing implementations

**Work**
- Inventory each existing model and printable output, including the OpenSCAD cat-bowl arm and enclosure box/lid, and the build123d window-controller parts. Identify their current entry points, configurations, output orientation and supported variations.
- Implement reusable comparison helpers such as `assert_stl_equal(actual, expected)`. Generate actual STL geometry using each model's **current** backend; do not require the new model contract or migrate models to capture their baseline.
- Choose and document the comparison algorithm, tessellation and tolerance after measuring representative outputs. Check both surfaces in both directions, report measured differences, reject empty or invalid meshes, and document sampling and feature-detection limits. Discuss any new dependency before adding it.
- Test the helper with equivalent geometry with different triangulation, translation, additions, removals, holes and invalid or empty inputs. It must fail for representative regressions in either direction.
- Check in reference STLs for each model's outputs, plus a few meaningful configuration variations where supported. Cases live under `tests/models/`; each identifies its part, config and reference. Confirm the reference and current result use the same units and print orientation.
- Add an explicit reference-generation/update command. Normal tests never rewrite references; reference changes require review and a reason in the commit.

**Acceptance**
- All newly added reference integration tests pass against the existing models before conversion. Deliberate representative geometry changes fail; tests do not depend on STL byte ordering.
- Document any model that cannot be baselined, why, and the proposed resolution before migrating it. Keep the four pre-existing window-controller ear-fillet failures visible and distinguish them from the new baseline suite.

### 2. Test existing common code

**Work**
- Inventory the shared geometry, configuration and tooling code under `src/forge/`, including the legacy rendering/enclosure paths and existing build123d utilities. Review the tests already covering their public behavior.
- Add focused unit tests where they close meaningful gaps in common behavior, using the current implementation. Cover representative successes, invalid input and relevant boundaries rather than exhaustively testing implementation details.
- Run the model reference suite as well, so the baseline continues to protect behavior when shared code changes. Keep existing valuable behavioral tests unless a specific replacement is agreed.

**Acceptance**
- New common-code tests and all stage 1 reference cases pass on the pre-migration implementation. Record existing unrelated failures separately; do not suppress or delete them.

### 3. Define the contract and migrate models to build123d

**Work**
- Implement the agreed `build.py` contract and YAML-to-Pydantic configuration loading. Define the shared named-part and assembly-instance types, units, error messages and print-to-assembly locations; avoid a registry or framework beyond these requirements.
- Adapt the existing build123d window controller first without changing geometry. Preserve all six assembled instances and the correct print orientations, including one printable foot with two instances. Add project YAML configurations, including meaningful shelf variations, and document use.
- Convert remaining models one at a time, using their **existing stage 1 reference STLs** as the acceptance baseline. Preserve the enclosure's configuration and box/lid behavior unless a specific change is agreed. Preserve supported variations and outputs.
- Run common-code and model integration tests throughout. Investigate any regression; do not silently relax tolerance or replace reference files. Discuss intentional geometry or behavior changes and review reference updates separately.
- Document how to add a model, configure a project and define assembly instances. Preserve working legacy entry points while their replacements are being built.

**Acceptance**
- Each converted model implements the contract and passes its existing reference cases and relevant common-code tests. Default and non-default configs work; window-controller assembled placements and print outputs remain correct.
- Any intentional difference has explicit approval, documented rationale and a separately reviewable reference update.

### 4. Unify live preview and STL export

**Work**
- Implement `forge build MODEL [CONFIG]`, with the agreed output directory and watch options. Load short model names and explicit directories, including external paths; validate YAML with the selected model's `Config`.
- Preview assembled instances using the contract. Preserve interactive viewing, fresh rebuilds and reconnect behavior; watch the supplied config as well as model/shared source.
- Export named printable parts from the same configured build, in print orientation, once per part even when the assembly has multiple instances. Support selecting a part and report clear input and write errors.
- Benchmark STL export on representative models. If cheap enough, each successful watch rebuild updates both viewer and STLs. Publish outputs safely, retain the last successful STLs after a failed build and do not delete unrelated files.
- Retain the working model-directory viewer and legacy commands until replacements have been validated.

**Acceptance**
- Default and explicit configs produce consistent preview and export geometry; selection, output paths, overwrite, failed builds and invalid input behave as documented.
- Exercise the viewer through real transport and verify source/config changes trigger rebuilding. Reload exported STLs and check part names, non-empty geometry and print orientations. Test on macOS and in the container, recording any environment not yet verified.

### 5. Add headless image views for agents

**Work**
- Evaluate a minimal headless PNG rendering approach for STL meshes on macOS and in the container; discuss dependency and maintenance tradeoffs before adding a dependency. Do not require OpenSCAD merely to view build123d output.
- Provide a separate agent-oriented snapshot command for STL files and configured model parts. Support isometric and X/Y/Z views, arbitrary camera position and target, predictable framing and individual-part selection. Support assembled views with distinguishable parts when placement information is available; standalone STL is a single mesh.
- Define coordinate and camera conventions, resolution and output names. Use sufficient contrast and visible edges where practical; require neither a browser nor a physical display.

**Acceptance**
- Generate and inspect real PNGs for an assembly and isolated part, including an arbitrary view that reveals an otherwise hidden feature. Validate image files, naming and camera/input errors. Verify both target environments or state which remains unverified.

### 6. Remove the legacy backend

**Work**
- After all retained models and workflows pass their baseline and common-code tests on build123d, remove obsolete SolidPython/OpenSCAD code, legacy commands and dependencies. Update documentation and tests; retain history in git, not a parallel backend.
- Ensure existing supported project configurations have a documented path to the new commands. The final CLI does not retain legacy commands.

**Acceptance**
- All retained models build through the new toolchain and their integration references pass. No production code under `src/` requires SolidPython or OpenSCAD; legacy commands are gone and no supported configuration is silently stranded.

## Decisions to settle before the relevant work

- **Stage 1:** comparison algorithm, tessellation, tolerance, feature-detection limits and tooling, based on measured examples. Reference updates are explicit and separately reviewed.
- **Stage 4:** measure whether STL export in watch mode is fast enough for iteration.
- **Stage 5:** rendering backend, dependency and camera/edge controls, after a small proof of concept on both platforms.
- **During migration:** discuss any intentional geometry differences or necessary configuration changes before accepting them.
