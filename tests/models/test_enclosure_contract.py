import pytest
from build123d import Location, Pos, Rot, export_stl
from pydantic import ValidationError

from forge.enclosure import EnclosureConfig, build_box, build_lid
from forge.model import load_config
from forge.models.enclosure.build import Config, build
from forge.render import render
from tests.enclosure.conftest import config as enclosure_config
from tests.models.reference_cases import REFERENCES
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


@pytest.mark.parametrize(
    "style,size,registration",
    [
        ("ROUNDED", 0, None),
        ("CHAMFERED", 1, dict(depth=2, thickness=1.2, clearance=0.25)),
    ],
)
def test_varied_cutouts_and_mounts_match_legacy(style, size, registration, tmp_path):
    mount = dict(x=50, y=40, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=6)
    cutouts = [
        dict(wall=wall, x=40, y=15, width=6, height=4, alignment="CENTER")
        for wall in ("FRONT", "BACK", "LEFT", "RIGHT")
    ]
    c = enclosure_config(edge_style=style, edge_size=size, registration=registration, mounts=[mount], cutouts=cutouts)
    parts = {part.name: part for part in build(c).parts}
    for name, legacy in [("box", build_box), ("lid", build_lid)]:
        expected = render(legacy(c), f"legacy_{name}", out_dir=tmp_path, show=False)
        actual = tmp_path / f"actual_{name}.stl"
        export_stl(parts[name].shape, actual, tolerance=0.01, angular_tolerance=0.1)
        assert_stl_equal(actual, expected)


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


@pytest.mark.parametrize(
    "changes",
    [
        dict(wall_thickness=4, registration=dict(depth=2, thickness=1.2, clearance=0.25)),
        dict(width=17, registration=dict(depth=2, thickness=6.24, clearance=0.25)),
        dict(width=17.21, registration=dict(depth=2, thickness=1.2, clearance=0.6)),
        dict(
            wall_thickness=6,
            floor_thickness=3,
            lid_thickness=6,
            lid_screw_diameter=1,
            edge_size=3,
            registration=dict(depth=2, thickness=1.2, clearance=0.25),
        ),
    ],
)
def test_registration_boundary_geometry_matches_legacy(changes, tmp_path):
    c = enclosure_config(**changes)
    parts = {part.name: part for part in build(c).parts}
    for name, legacy in [("box", build_box), ("lid", build_lid)]:
        expected = render(legacy(c), f"legacy_{name}", out_dir=tmp_path, show=False)
        actual = tmp_path / f"actual_{name}.stl"
        export_stl(parts[name].shape, actual, tolerance=0.01, angular_tolerance=0.1)
        assert_stl_equal(actual, expected)
