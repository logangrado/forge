import pytest

from tests.models.reference_cases import CASES, REFERENCES, generate
from tests.models.stl_equal import assert_stl_equal


@pytest.mark.parametrize("case", CASES)
def test_current_model_matches_reference(case, tmp_path):
    actual = tmp_path / f"{case}.stl"
    generate(case, actual)
    assert_stl_equal(actual, REFERENCES / f"{case}.stl")
