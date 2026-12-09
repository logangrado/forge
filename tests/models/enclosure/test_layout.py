import pytest
from pydantic import ValidationError

from forge.models.enclosure.schema import load_config

from .test_geometry import build_box, build_lid


class TestLayoutBehavior:
    def test_layout_dimensions_are_translation_invariant(self):
        cfg = load_config("projects/air-exchanger/config.yaml")
        data = cfg.model_dump()
        shifted = [c | {"x": c["x"] - 200, "y": c["y"] + 50} for c in data["components"]]
        moved = type(cfg).model_validate(data | {"components": shifted})
        assert (moved.width, moved.depth) == pytest.approx((161, 79))
        for part in (build_box, build_lid):
            original, translated = part(cfg), part(moved)
            assert (original - translated).volume == pytest.approx(0, abs=1e-6)
            assert (translated - original).volume == pytest.approx(0, abs=1e-6)

    def test_empty_components_and_legacy_dimensions_are_rejected(self):
        cfg = load_config("projects/air-exchanger/config.yaml")
        for change in ({"components": []}, {"width": 173}, {"depth": 69.5}):
            with pytest.raises(ValidationError):
                type(cfg).model_validate(cfg.model_dump() | change)

    def test_rotated_single_footprint_dimensions(self):
        cfg = load_config("projects/air-exchanger/config.yaml")
        component = dict(x=-20, y=-10, width=20, depth=10, rotation=45, alignment="CENTER")
        result = type(cfg).model_validate(cfg.model_dump() | {"components": [component], "cutouts": []})
        assert (result.width, result.depth) == pytest.approx((30 * 2**0.5 / 2 + 30,) * 2)

    @pytest.mark.parametrize(
        "rotation,width,depth", [(0, 20, 10), (90, 10, 20), (-90, 10, 20), (45, 15 * 2**0.5, 15 * 2**0.5)]
    )
    def test_single_footprint_rotations(self, rotation, width, depth):
        cfg = load_config("projects/air-exchanger/config.yaml")
        component = dict(x=-20, y=-10, width=20, depth=10, rotation=rotation, alignment="CENTER")
        result = type(cfg).model_validate(cfg.model_dump() | {"components": [component], "cutouts": []})
        assert (result.width, result.depth) == pytest.approx((width + 30, depth + 30))

    @pytest.mark.parametrize(
        "alignment,x_factor,y_factor",
        [
            ("LOWER_LEFT", 0, 0),
            ("BOTTOM", 0.5, 0),
            ("LOWER_RIGHT", 1, 0),
            ("LEFT", 0, 0.5),
            ("CENTER", 0.5, 0.5),
            ("RIGHT", 1, 0.5),
            ("UPPER_LEFT", 0, 1),
            ("TOP", 0.5, 1),
            ("UPPER_RIGHT", 1, 1),
        ],
    )
    def test_alignment_positions_rotated_bounding_rectangle(self, alignment, x_factor, y_factor):
        cfg = load_config("projects/air-exchanger/config.yaml")
        components = [
            dict(x=0, y=0, width=10, depth=10, alignment="LOWER_LEFT"),
            dict(x=100, y=100, width=20, depth=10, rotation=90, alignment=alignment),
        ]
        result = type(cfg).model_validate(cfg.model_dump() | {"components": components, "cutouts": []})
        assert (result.width, result.depth) == pytest.approx((140 - 10 * x_factor, 150 - 20 * y_factor))

    def test_rotated_mount_collision_is_rejected(self):
        cfg = load_config("projects/air-exchanger/config.yaml")
        mount = dict(x=5, y=5, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=4)
        component = dict(x=0, y=0, width=20, depth=20, rotation=45, alignment="LOWER_LEFT", mounts=[mount])
        with pytest.raises(ValidationError, match="overlap"):
            type(cfg).model_validate(cfg.model_dump() | {"components": [component, component], "cutouts": []})

    @pytest.mark.parametrize("change", [{"padding": -1}, {"padding": float("nan")}, {"rotation": float("inf")}])
    def test_invalid_padding_and_rotation_are_rejected(self, change):
        cfg = load_config("projects/air-exchanger/config.yaml")
        data = cfg.model_dump()
        if "rotation" in change:
            data["components"][0].update(change)
        else:
            data.update(change)
        with pytest.raises(ValidationError):
            type(cfg).model_validate(data)
