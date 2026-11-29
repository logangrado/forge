"""Generate reviewed model references: uv run python -m tests.models.reference_cases."""

from pathlib import Path
from tempfile import TemporaryDirectory

from build123d import export_stl

from forge.enclosure import EnclosureConfig, build_box, build_lid, load_config
from forge.models.cat_bowl_arm.build import Config as CatConfig
from forge.models.cat_bowl_arm.build import build as build_cat
from forge.models.cat_bowl_arm.cat_bowl_arm import SCAD_INCLUDES
from forge.models.cat_bowl_arm.cat_bowl_arm import build as build_legacy_cat
from forge.models.enclosure.build import build as build_enclosure
from forge.models.window_controller.bracket import build_bracket
from forge.models.window_controller.config import Config
from forge.models.window_controller.coupling import build_coupling
from forge.models.window_controller.foot import build_foot
from forge.models.window_controller.housing import build_housing
from forge.models.window_controller.panel import build_panel
from forge.render import render

ROOT = Path(__file__).resolve().parents[2]
REFERENCES = Path(__file__).parent / "references"
CASES = (
    "cat_default",
    "cat_long_arm",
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
        config = CatConfig(arm_nub_center_x=62) if case == "cat_long_arm" else CatConfig()
        model = build_cat(config)
        shapes = [part.shape.moved(instance.location) for part in model.parts for instance in part.instances]
        assembled = shapes[0].fuse(*shapes[1:])
        export_stl(assembled, out, tolerance=0.01, angular_tolerance=0.1)
    elif case.startswith("enclosure_"):
        config = enclosure_config(case)
        model = build_enclosure(config)
        name = "box" if case.startswith("enclosure_box") else "lid"
        part = next(part for part in model.parts if part.name == name)
        export_stl(part.shape, out, tolerance=0.01, angular_tolerance=0.1)
    else:
        generate(case, out)


def enclosure_config(case: str) -> EnclosureConfig:
    config = load_config(ROOT / "config/air_exchanger.yaml")
    data = config.model_dump()
    if case == "enclosure_box_chamfered":
        data["edges"] = {"style": "CHAMFERED", "size": 2}
    elif case == "enclosure_lid_unregistered":
        data["lid"]["registration"] = None
    return EnclosureConfig.model_validate(data)


def generate(case: str, out: Path) -> None:
    if case.startswith("cat_"):
        config = CatConfig(arm_nub_center_x=62) if case == "cat_long_arm" else CatConfig()
        with TemporaryDirectory() as tmp:
            result = render(build_legacy_cat(config), "cat", out_dir=Path(tmp), show=False, includes=SCAD_INCLUDES)
            out.write_bytes(result.read_bytes())
    elif case.startswith("enclosure_"):
        config = enclosure_config(case)
        builder = build_box if case.startswith("enclosure_box") else build_lid
        with TemporaryDirectory() as tmp:
            result = render(builder(config), "enclosure", out_dir=Path(tmp), show=False)
            out.write_bytes(result.read_bytes())
    else:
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
    REFERENCES.mkdir(exist_ok=True)
    for case in CASES:
        print(case, flush=True)
        generate(case, REFERENCES / f"{case}.stl")
