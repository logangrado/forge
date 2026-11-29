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
viewer. This is not the future `forge build` export command. For a new model,
provide its configuration and print-oriented geometry, then specify assembly
locations instead of baking placement into the printable shapes.
