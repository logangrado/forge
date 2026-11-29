import pytest

from tests.models.reference_cases import CASES, REFERENCES, generate, generate_actual
from tests.models.stl_equal import assert_stl_equal


@pytest.mark.parametrize("case", CASES)
def test_current_model_matches_reference(case, tmp_path):
    actual = tmp_path / f"{case}.stl"
    generate_actual(case, actual)
    assert_stl_equal(actual, REFERENCES / f"{case}.stl")


@pytest.mark.parametrize(
    "case",
    [
        "cat_default",
        "cat_long_arm",
        "enclosure_box",
        "enclosure_lid",
        "enclosure_box_chamfered",
        "enclosure_lid_unregistered",
    ],
)
def test_legacy_reference_generator_preserves_baseline(case, tmp_path):
    reference = tmp_path / f"{case}.stl"
    generate(case, reference)
    assert_stl_equal(reference, REFERENCES / f"{case}.stl")
