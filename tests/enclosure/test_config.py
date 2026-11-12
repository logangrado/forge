import pytest
from pydantic import ValidationError

from forge.enclosure import build_box, build_lid, load_config

from .conftest import config


class TestConfiguration:
    @pytest.mark.parametrize(
        "changes",
        [
            {"width": 0},
            {"height": float("nan")},
            {"lid_pilot_allowance": 3},
            {"lid_pilot_depth": 30},
            {"lid_boss_diameter": 3},
            {"lid_clearance_allowance": 20},
            {
                "mounts": [
                    dict(x=50, y=40, screw_diameter=2, height=29, wall_thickness=1, pilot_allowance=0.3, pilot_depth=2)
                ]
            },
            {
                "mounts": [
                    dict(x=2, y=2, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=2)
                ]
            },
            {"cutouts": [dict(wall="FRONT", x=50, y=2, width=10, height=5, alignment="CENTER")]},
        ],
    )
    def test_rejects_invalid_configuration(self, changes):
        with pytest.raises(ValidationError):
            config(**changes)

    def test_loads_example(self):
        cfg = load_config("config/air_exchanger.yaml")
        assert len(cfg.mounts) == 8
        assert cfg.cutouts == []

    @pytest.mark.parametrize("part", [build_box, build_lid])
    @pytest.mark.parametrize("mutation", ["field", "nested", "list"])
    def test_build_revalidates_mutated_configuration(self, part, mutation):
        cfg = config(
            mounts=[dict(x=50, y=40, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=2)]
        )
        if mutation == "field":
            cfg.width = -1
        elif mutation == "nested":
            cfg.mounts[0].pilot_allowance = 3
        else:
            cfg.mounts.append(cfg.mounts[0])
        with pytest.raises(ValidationError):
            part(cfg)

    @pytest.mark.parametrize("wall,length", [("FRONT", 100), ("BACK", 100), ("LEFT", 80), ("RIGHT", 80)])
    @pytest.mark.parametrize("side", ["start", "end"])
    def test_cutout_rejects_intrusion_into_perpendicular_wall(self, wall, length, side):
        x = 1 if side == "start" else length - 3
        cutout = dict(wall=wall, x=x, y=15, width=2, height=4, alignment="LOWER_LEFT")
        with pytest.raises(ValidationError, match="wall edge"):
            config(cutouts=[cutout])

    def test_multiple_features_enforce_clearance_boundaries(self):
        mount = dict(x=50, y=40, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=2)
        other = mount | {"x": 54.011}
        cuts = [
            dict(wall="FRONT", x=35, y=12, width=5, height=5, alignment="LOWER_LEFT"),
            dict(wall="FRONT", x=40.011, y=12, width=5, height=5, alignment="LOWER_LEFT"),
        ]
        config(mounts=[mount, other], cutouts=cuts)
        with pytest.raises(ValidationError, match="overlap"):
            config(mounts=[mount, other | {"x": 54}], cutouts=cuts)
        with pytest.raises(ValidationError, match="overlap"):
            config(mounts=[mount, other], cutouts=[cuts[0], cuts[1] | {"x": 40}])
