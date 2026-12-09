import pytest
from build123d import Location, Pos, export_stl

from forge.models.cat_bowl_arm.build import Config, build
from tests.models.reference_cases import CAT_ADDITIONAL, REFERENCES, cat_config
from tests.models.stl_equal import assert_stl_equal


def assembled(model):
    shapes = [part.shape.moved(instance.location) for part in model.parts for instance in part.instances]
    return shapes[0].fuse(*shapes[1:])


@pytest.mark.parametrize(
    ("case", "config"),
    [("cat_default", Config()), ("cat_long_arm", Config(arm_nub_center_x=62))],
)
def test_assembled_parts_match_existing_reference(case, config, tmp_path):
    actual = tmp_path / f"{case}.stl"
    export_stl(assembled(build(config)), actual, tolerance=0.01, angular_tolerance=0.1)
    assert_stl_equal(actual, REFERENCES / f"{case}.stl")


@pytest.mark.parametrize("config", [Config(), Config(spacing_nub_h=4, hinge_post_hole_d=2.6)])
def test_parts_are_print_oriented_and_assemble_with_continuous_hinge_hole(config):
    model = build(config)
    parts = {part.name: part for part in model.parts}
    assert set(parts) == {"arm", "spacing_nub"}
    arm, nub = parts["arm"], parts["spacing_nub"]
    assert [len(arm.shape.solids()), len(nub.shape.solids())] == [1, 1]
    assert [arm.shape.bounding_box().min.Z, nub.shape.bounding_box().min.Z] == pytest.approx([0, 0], abs=1e-6)
    assert nub.shape.bounding_box().max.Z == pytest.approx(config.spacing_nub_h)
    assert [(i.name, i.location) for i in arm.instances] == [("arm", Location())]
    assert [(i.name, i.location) for i in nub.instances] == [("spacing_nub", Pos(0, 0, -config.spacing_nub_h))]
    assert [arm.shape.is_inside((0, 0, 0.5)), nub.shape.is_inside((0, 0, config.spacing_nub_h / 2))] == [False, False]
    assert [arm.shape.is_inside((1.5, 0, 0.5)), nub.shape.is_inside((1.5, 0, config.spacing_nub_h / 2))] == [True, True]


@pytest.mark.parametrize("case", CAT_ADDITIONAL)
def test_additional_configurations_produce_valid_connected_parts(case, tmp_path):
    config = cat_config(case)
    model = build(config)
    assert [(part.name, part.shape.is_valid, len(part.shape.solids())) for part in model.parts] == [
        ("arm", True, 1),
        ("spacing_nub", True, 1),
    ]
    assert model.parts[1].shape.bounding_box().size.Z == pytest.approx(config.spacing_nub_h)
    actual = tmp_path / f"{case}.stl"
    export_stl(assembled(model), actual, tolerance=0.01, angular_tolerance=0.1)
    assert_stl_equal(actual, REFERENCES / f"{case}.stl")


@pytest.mark.parametrize("radius", [0, -1])
def test_rejects_nonpositive_arm_corner_radius(radius):
    with pytest.raises(ValueError, match="arm_corner_r must be positive"):
        build(Config(arm_corner_r=radius))


def test_accepts_positive_arm_corner_radius():
    assert len(build(Config(arm_corner_r=0.5)).parts[0].shape.solids()) == 1
