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
