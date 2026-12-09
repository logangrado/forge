import os
import subprocess
import sys

import pytest

from tests.models.reference_cases import CASES, REFERENCES, ROOT, generate_actual
from tests.models.stl_equal import assert_stl_equal


@pytest.mark.parametrize("case", CASES)
def test_current_model_matches_reference(case, tmp_path):
    actual = tmp_path / f"{case}.stl"
    generate_actual(case, actual)
    assert_stl_equal(actual, REFERENCES / f"{case}.stl")


def test_candidate_generation_does_not_overwrite_references(tmp_path):
    before = {path.name: path.read_bytes() for path in REFERENCES.glob("*.stl")}
    env = os.environ | {"PYTHONPATH": os.pathsep.join([str(ROOT), os.environ.get("PYTHONPATH", "")])}
    subprocess.run([sys.executable, "-m", "tests.models.reference_cases"], cwd=tmp_path, env=env, check=True)
    after = {path.name: path.read_bytes() for path in REFERENCES.glob("*.stl")}
    assert after == before
    assert {path.name for path in (tmp_path / "build/model-reference-candidates").glob("*.stl")} == set(before)
