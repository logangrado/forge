"""Generate current-model candidates: uv run python -m tests.models.reference_cases."""

from pathlib import Path

from build123d import export_stl

from forge.models.cat_bowl_arm.build import Config as CatConfig
from forge.models.cat_bowl_arm.build import build as build_cat
from forge.models.enclosure.build import build as build_enclosure
from forge.models.enclosure.schema import EnclosureConfig, load_config
from forge.models.window_controller.bracket import build_bracket
from forge.models.window_controller.config import Config
from forge.models.window_controller.coupling import build_coupling
from forge.models.window_controller.foot import build_foot
from forge.models.window_controller.housing import build_housing
from forge.models.window_controller.panel import build_panel
from tests.models.enclosure.conftest import config as fixture_enclosure_config

ROOT = Path(__file__).resolve().parents[2]
REFERENCES = Path(__file__).parent / "references"
CAT_ADDITIONAL = {
    "cat_chamfer_zero": dict(chamfer=0),
    "cat_outer_radius_zero": dict(arm_l_outer_r=0),
    "cat_varied": dict(base_diameter=34, hinge_post_h=16, arm_width=6, spacing_nub_h=4, hinge_post_hole_d=2.6),
}

_mount = dict(x=50, y=40, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=6)
_cutouts = [
    dict(wall=wall, x=40, y=15, width=6, height=4, alignment="CENTER") for wall in ("FRONT", "BACK", "LEFT", "RIGHT")
]
ENCLOSURE_ADDITIONAL = {
    "varied_rounded": dict(edge_style="ROUNDED", edge_size=0, registration=None, mounts=[_mount], cutouts=_cutouts),
    "varied_chamfered": dict(
        edge_style="CHAMFERED",
        edge_size=1,
        registration=dict(depth=2, thickness=1.2, clearance=0.25),
        mounts=[_mount],
        cutouts=_cutouts,
    ),
    "boundary_wall": dict(wall_thickness=4, registration=dict(depth=2, thickness=1.2, clearance=0.25)),
    "boundary_width": dict(width=17, registration=dict(depth=2, thickness=6.24, clearance=0.25)),
    "boundary_clearance": dict(width=17.21, registration=dict(depth=2, thickness=1.2, clearance=0.6)),
    "boundary_thick": dict(
        wall_thickness=6,
        floor_thickness=3,
        lid_thickness=6,
        lid_screw_diameter=1,
        edge_size=3,
        registration=dict(depth=2, thickness=1.2, clearance=0.25),
    ),
}

CASES = (
    "cat_default",
    "cat_long_arm",
    *CAT_ADDITIONAL,
    *(f"enclosure_{case}_{part}" for case in ENCLOSURE_ADDITIONAL for part in ("box", "lid")),
    "enclosure_box",
    "enclosure_lid",
    "enclosure_box_chamfered",
    "enclosure_lid_unregistered",
    "window_housing",
    "window_panel",
    "window_bracket",
    "window_foot",
    "window_coupling",
    "window_coupling_clearance",
)


def generate_actual(case: str, out: Path) -> None:
    if case.startswith("cat_"):
        config = cat_config(case)
        model = build_cat(config)
        shapes = [part.shape.moved(instance.location) for part in model.parts for instance in part.instances]
        assembled = shapes[0].fuse(*shapes[1:])
        export_stl(assembled, out, tolerance=0.01, angular_tolerance=0.1)
    elif case.startswith("enclosure_"):
        if case.startswith(("enclosure_varied_", "enclosure_boundary_")):
            config_case, name = case.removeprefix("enclosure_").rsplit("_", 1)
            config = additional_enclosure_config(config_case)
        else:
            config = enclosure_config(case)
            name = "box" if case.startswith("enclosure_box") else "lid"
        model = build_enclosure(config)
        part = next(part for part in model.parts if part.name == name)
        export_stl(part.shape, out, tolerance=0.01, angular_tolerance=0.1)
    else:
        generate_window(case, out)


def cat_config(case: str) -> CatConfig:
    if case == "cat_long_arm":
        return CatConfig(arm_nub_center_x=62)
    return CatConfig(**CAT_ADDITIONAL.get(case, {}))


def additional_enclosure_config(case: str) -> EnclosureConfig:
    return fixture_enclosure_config(**ENCLOSURE_ADDITIONAL[case])


def enclosure_config(case: str) -> EnclosureConfig:
    config = load_config(ROOT / "projects/air-exchanger/config.yaml")
    data = config.model_dump()
    if case == "enclosure_box_chamfered":
        data["edges"] = {"style": "CHAMFERED", "size": 2}
    elif case == "enclosure_lid_unregistered":
        data["lid"]["registration"] = None
    return EnclosureConfig.model_validate(data)


def generate_window(case: str, out: Path) -> None:
    builders = {
        "window_housing": build_housing,
        "window_panel": build_panel,
        "window_bracket": build_bracket,
        "window_foot": build_foot,
        "window_coupling": build_coupling,
        "window_coupling_clearance": build_coupling,
    }
    config = Config(coupling={"motor_clearance": 0.4}) if case == "window_coupling_clearance" else Config()
    part = builders[case](config)
    if not part.is_valid or not part.solids():
        raise ValueError(f"{case}: invalid or empty solid")
    export_stl(part, out, tolerance=0.01, angular_tolerance=0.1)


if __name__ == "__main__":
    candidates = Path("build/model-reference-candidates")
    candidates.mkdir(parents=True, exist_ok=True)
    for case in CASES:
        print(case, flush=True)
        generate_actual(case, candidates / f"{case}.stl")
