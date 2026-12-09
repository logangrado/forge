import pytest
from build123d import Location, Pos, Rot, export_stl
from pydantic import ValidationError

from forge.model import load_config
from forge.models.enclosure.build import Config, build
from forge.models.enclosure.schema import EnclosureConfig
from tests.models.enclosure.conftest import config as enclosure_config
from tests.models.reference_cases import REFERENCES, additional_enclosure_config
from tests.models.reference_cases import enclosure_config as reference_config
from tests.models.stl_equal import assert_stl_equal


@pytest.mark.parametrize(
    ("case", "part_name"),
    [
        ("enclosure_box", "box"),
        ("enclosure_lid", "lid"),
        ("enclosure_box_chamfered", "box"),
        ("enclosure_lid_unregistered", "lid"),
    ],
)
def test_printable_part_matches_legacy_reference(case, part_name, tmp_path):
    assert issubclass(Config, EnclosureConfig)
    model = build(reference_config(case))
    parts = {part.name: part for part in model.parts}
    assert set(parts) == {"box", "lid"}
    actual = tmp_path / f"{case}.stl"
    export_stl(parts[part_name].shape, actual, tolerance=0.01, angular_tolerance=0.1)
    assert_stl_equal(actual, REFERENCES / f"{case}.stl")


def test_default_config_builds_model_from_defaults():
    model = build()
    assert [part.name for part in model.parts] == ["box", "lid"]


def test_config_accepts_full_yaml_and_partial_overrides(tmp_path):
    full = reference_config("enclosure_box").model_dump()
    assert Config.model_validate(full).model_dump() == EnclosureConfig.model_validate(full).model_dump()
    path = tmp_path / "override.yaml"
    path.write_text("height: 50\n")
    assert load_config(path, Config).height == 50


@pytest.mark.parametrize("style,clearance", [("ROUNDED", 0.25), ("CHAMFERED", 0), ("ROUNDED", 0)])
def test_parts_print_flat_and_registered_lid_assembles_without_intersection(style, clearance):
    c = enclosure_config(edge_style=style, edge_size=1, registration=dict(depth=2, thickness=1.2, clearance=clearance))
    parts = {part.name: part for part in build(c).parts}
    box, lid = parts["box"], parts["lid"]
    assert [(i.name, i.location) for i in box.instances] == [("box", Location())]
    assert [(i.name, i.location) for i in lid.instances] == [
        ("lid", Pos(0, c.depth, c.height + c.lid.thickness) * Rot(180, 0, 0))
    ]
    assert [box.shape.bounding_box().min.Z, lid.shape.bounding_box().min.Z] == pytest.approx([0, 0], abs=1e-6)
    assembled_lid = lid.shape.moved(lid.instances[0].location)
    assert (box.shape & assembled_lid).volume == pytest.approx(0, abs=1e-7)
    for x, y in [(4, 4), (96, 4), (4, 76), (96, 76)]:
        assert [box.shape.is_inside((x, y, c.height - 0.5)), assembled_lid.is_inside((x, y, c.height + 0.5))] == [
            False,
            False,
        ]
        assert [
            box.shape.is_inside((x + 1.9, y, c.height - 0.5)),
            assembled_lid.is_inside((x + 1.9, y, c.height + 0.5)),
        ] == [True, True]


@pytest.mark.parametrize("case", ["varied_rounded", "varied_chamfered"])
def test_varied_cutouts_and_mounts_are_present(case, tmp_path):
    c = additional_enclosure_config(case)
    parts = {part.name: part.shape for part in build(c).parts}
    assert set(parts) == {"box", "lid"}
    for name, shape in parts.items():
        actual = tmp_path / f"{name}.stl"
        export_stl(shape, actual, tolerance=0.01, angular_tolerance=0.1)
        assert_stl_equal(actual, REFERENCES / f"enclosure_{case}_{name}.stl")
    box = parts["box"]
    assert [
        box.is_inside(point)
        for point in [(40, 1, 15), (60, 79, 15), (1, 40, 15), (99, 40, 15), (50, 40, 6), (51.5, 40, 6)]
    ] == [False, False, False, False, False, True]


def test_config_validation_and_build_revalidate_mutated_values():
    with pytest.raises(ValidationError):
        Config.model_validate(enclosure_config().model_dump() | {"height": 0})
    c = enclosure_config()
    c.lid.fastener.pilot_allowance = c.lid.fastener.screw_diameter
    with pytest.raises(ValidationError):
        build(c)


def test_pilot_depth_boundary_is_inherited():
    enclosure_config(lid_pilot_depth=29)
    with pytest.raises(ValidationError):
        enclosure_config(lid_pilot_depth=29.01)


def test_bosses_join_walls_when_wall_thickness_equals_boss_radius():
    c = enclosure_config(wall_thickness=4, registration=dict(depth=2, thickness=1.2, clearance=0.25))
    model = build(c)
    assert [len(part.shape.solids()) for part in model.parts] == [1, 1]


def test_registration_accepts_thickness_near_interior_width_limit():
    c = enclosure_config(width=17, registration=dict(depth=2, thickness=6.24, clearance=0.25))
    lid = next(part.shape for part in build(c).parts if part.name == "lid")
    assert len(lid.solids()) == 1


@pytest.mark.parametrize("case", ["boundary_wall", "boundary_width", "boundary_clearance", "boundary_thick"])
def test_registration_boundary_geometry_is_connected(case, tmp_path):
    c = additional_enclosure_config(case)
    parts = {part.name: part for part in build(c).parts}
    assert [(name, part.shape.is_valid, len(part.shape.solids())) for name, part in parts.items()] == [
        ("box", True, 1),
        ("lid", True, 1),
    ]
    for name, part in parts.items():
        actual = tmp_path / f"{name}.stl"
        export_stl(part.shape, actual, tolerance=0.01, angular_tolerance=0.1)
        assert_stl_equal(actual, REFERENCES / f"enclosure_{case}_{name}.stl")
    assembled_lid = parts["lid"].shape.moved(parts["lid"].instances[0].location)
    overlap = parts["box"].shape & assembled_lid
    assert overlap is None or overlap.volume == pytest.approx(0, abs=1e-7)
