# Build123d model contract

A model directory's `build.py` exports a defaultable Pydantic `Config` and
`build(config: Config) -> forge.model.Model`. Dimensions are millimetres.
A `Model` contains uniquely named `PrintablePart`s, each with a valid nonempty
build123d `Part` in print orientation and at least one `AssemblyInstance`.
Instance names are unique across the model. Each instance's build123d `Location`
transforms its printable shape into assembly coordinates; use an identity
location for a part already in place. Repeated instances share one printable
part. The viewer applies these placements and retains support for external
legacy model directories with `PART_NAMES` and a tuple-returning `build()`.

Project YAML files are mappings validated against the model's `Config`; omitted
fields use schema defaults. Duplicate mapping keys are rejected at every level,
including keys introduced by YAML merges. Use `uv run build MODEL [CONFIG]` for the existing
viewer. For a new model,
provide its configuration and print-oriented geometry, then specify assembly
locations instead of baking placement into the printable shapes.

Export printable parts with `uv run forge build MODEL [CONFIG]`. Omit CONFIG
for schema defaults; outputs default to `build/<model>/<config-stem-or-default>/`.
Use `--out-dir` (also `--out` or `-o`) to choose a directory, `--part NAME`
to export one printable part, and `--watch` (`-w`) to open the assembly viewer
and rebuild on model, shared source, or configuration changes. Each printable
part is exported once, regardless of its number of assembly instances.

Forge records output hashes in a versioned `.forge-outputs.json` and refuses
to overwrite an unrecognized manifest or untracked or modified STL files. Keep
that manifest with the outputs for later rebuilds. Other files are left alone.
Outputs and backups are staged before publication; if publication fails, Forge
restores previous files by rename. Persistent filesystem errors can also prevent
rollback, and a process or machine crash during publication is not atomic. The existing `uv run build` viewer and
legacy commands remain available during migration.

## Headless snapshots

`uv run forge snapshot TARGET [CONFIG]` writes 800×800 PNGs without a display,
OpenSCAD or browser. TARGET is an STL path, model name or model directory. A model
uses its configured assembly instances; `--part NAME` selects a printable part
and all its instances. An STL cannot use CONFIG or `--part`. By default the
files `iso.png`, `x.png`, `y.png` and `z.png` go in
`build/<model-or-stl-stem>/<config-stem-or-default>/snapshots/`. Use `-o DIR`
to override the directory. Existing output files are rejected by default; pass
`--overwrite` to deliberately replace them. All requested names are checked
before writing. Images are staged before publication and each file is published
atomically; a failure during publication may leave some views updated.
Symbolic-link outputs are rejected even with `--overwrite`.

Views are orthographic, fitted to the complete projected bounds with a margin.
X/Y/Z cameras look from the positive axis toward the origin; iso looks from
(+X, -Y, +Z). Z is up except when the camera direction is numerically
parallel to Z, where Y is up. To choose a
view instead, supply both `--camera X Y Z --target X Y Z`; this writes
`custom.png`. Coordinates are model millimetres; their difference defines the
view direction, while framing remains automatic (the target is not a framing
center). Camera and target must be finite and distinct. Orthographic projection
has no near plane, so geometry behind the camera position is still shown.
Triangles are depth-tested per pixel; colors distinguish model parts, with
flat lighting and silhouette contrast. Images are visual aids, not geometry
regression tests.
