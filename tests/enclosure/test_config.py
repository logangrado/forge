import pytest
from pydantic import ValidationError

from forge.enclosure import build_box, build_lid, load_config

from .conftest import config


class TestConfiguration:
    def test_edge_style_defaults_to_rounded(self):
        assert config().edge_style == "ROUNDED"

    @pytest.mark.parametrize("style", ["ROUNDED", "CHAMFERED"])
    def test_zero_edge_size_is_valid(self, style):
        assert config(edge_style=style, edge_size=0).edge_size == 0

    @pytest.mark.parametrize("changes", [{"edge_style": "SQUARE"}, {"edge_size": -1}, {"edge_size": float("nan")}])
    def test_rejects_invalid_edge_parameters(self, changes):
        with pytest.raises(ValidationError):
            config(**changes)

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

    @pytest.mark.parametrize("size", [2.001, float("inf")])
    def test_rejects_edge_size_exceeding_material(self, size):
        with pytest.raises(ValidationError):
            config(edge_size=size)

    def test_accepts_edge_size_equal_to_half_lid_thickness(self):
        assert config(edge_size=1).edge_size == 1

    def test_rejects_edge_size_above_half_lid_thickness(self):
        with pytest.raises(ValidationError, match="edge_size"):
            config(edge_size=1.001)

    @pytest.mark.parametrize("dimension", ["width", "depth"])
    def test_interior_cavity_requires_positive_offset_core(self, dimension):
        options = dict(
            edge_size=2,
            lid_thickness=4,
            lid_boss_diameter=2.1,
            lid_screw_diameter=0.1,
            lid_pilot_allowance=0.05,
            lid_clearance_allowance=0,
        )
        config(**{dimension: 8.002}, **options)
        with pytest.raises(ValidationError, match="interior"):
            config(**{dimension: 8}, **options)

    def test_rejects_lid_hole_intruding_into_edge_treatment(self):
        with pytest.raises(ValidationError, match="clearance holes"):
            config(
                wall_thickness=0.5,
                lid_boss_diameter=2.1,
                lid_screw_diameter=0.1,
                lid_pilot_allowance=0.05,
                lid_clearance_allowance=1.9,
                edge_size=0.1,
            )

    def test_mount_clear_of_boss_extension_corner_is_accepted(self):
        mount = dict(x=10.2, y=10.2, screw_diameter=1, height=5, wall_thickness=0.5, pilot_allowance=0.2, pilot_depth=2)
        config(mounts=[mount])

    def test_rejects_mount_in_added_boss_extension(self):
        mount = dict(x=3.5, y=10.5, screw_diameter=1, height=5, wall_thickness=0.5, pilot_allowance=0.2, pilot_depth=2)
        with pytest.raises(ValidationError):
            config(mounts=[mount])

    def test_rejects_cutout_in_floor_edge(self):
        cutout = dict(wall="FRONT", x=40, y=2.5, width=5, height=4, alignment="LOWER_LEFT")
        with pytest.raises(ValidationError, match="edge treatment"):
            config(edge_size=1, cutouts=[cutout])

    def test_loads_example(self):
        cfg = load_config("config/air_exchanger.yaml")
        assert sum(len(c.mounts) for c in cfg.components) == 8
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
            cfg.components[0].mounts[0].pilot_allowance = 3
        else:
            cfg.components[0].mounts.append(cfg.components[0].mounts[0])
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


class TestComponents:
    @pytest.mark.parametrize(
        "x,y,cutouts,error",
        [
            (4, 40, [], "wall"),
            (11.5, 5.5, [], "overlap"),
            (50, 4, [dict(wall="FRONT", x=45, y=3, width=10, height=4, alignment="LOWER_LEFT")], "wall"),
        ],
    )
    def test_translated_mount_rejects_wall_boss_and_cutout_intrusions(self, x, y, cutouts, error):
        mount = dict(x=2, y=3, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=2)
        component = dict(x=x + 8, y=y + 2, width=20, depth=10, alignment="CENTER", mounts=[mount])
        with pytest.raises(ValidationError, match=error):
            config(components=[component], cutouts=cutouts)

    @pytest.mark.parametrize(
        "x,y,cutouts",
        [
            (4.02, 40, []),
            (11.52, 5.5, []),
            (50, 4.02, [dict(wall="FRONT", x=45, y=3, width=10, height=4, alignment="LOWER_LEFT")]),
        ],
    )
    def test_translated_mount_accepts_clear_wall_boss_and_cutout(self, x, y, cutouts):
        mount = dict(x=2, y=3, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=2)
        component = dict(x=x + 8, y=y + 2, width=20, depth=10, alignment="CENTER", mounts=[mount])
        config(components=[component], cutouts=cutouts)

    def test_fixture_rejects_mounts_and_components_together(self):
        with pytest.raises(ValueError, match="both mounts and components"):
            config(mounts=[], components=[])

    def test_rejects_overlap_between_components(self):
        mount = dict(x=2, y=3, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=2)
        component = dict(x=40, y=40, width=20, depth=10, alignment="LOWER_LEFT", mounts=[mount])
        with pytest.raises(ValidationError, match="overlap"):
            config(components=[component, component | {"x": 44}])

    def test_rejects_old_schema(self):
        with pytest.raises(ValidationError):
            config().model_validate(config().model_dump() | {"mounts": []})

    @pytest.mark.parametrize("part", [build_box, build_lid])
    @pytest.mark.parametrize("field,value", [("width", 0), ("alignment", "center"), ("x", 1)])
    def test_build_revalidates_component_mutations(self, part, field, value):
        mount = dict(x=2, y=3, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=2)
        cfg = config(components=[dict(x=40, y=40, width=20, depth=10, alignment="LOWER_LEFT", mounts=[mount])])
        setattr(cfg.components[0], field, value)
        with pytest.raises(ValidationError):
            part(cfg)

    def test_example_mount_positions_are_unchanged(self):
        cfg = load_config("config/air_exchanger.yaml")
        assert [
            (c.x + m.x, c.y + m.y, m.screw_diameter, m.height, m.wall_thickness, m.pilot_allowance, m.pilot_depth)
            for c in cfg.components
            for m in c.mounts
            if c.alignment == "LOWER_LEFT"
        ] == [
            (15, 15, 2, 5, 1.5, 0.3, 4),
            (50.5, 15, 2, 5, 1.5, 0.3, 4),
            (15, 94, 2, 5, 1.5, 0.3, 4),
            (50.5, 94, 2, 5, 1.5, 0.3, 4),
            (70, 30, 3, 5, 1.5, 0.5, 4),
            (103, 30, 3, 5, 1.5, 0.5, 4),
            (70, 75, 3, 5, 1.5, 0.5, 4),
            (103, 75, 3, 5, 1.5, 0.5, 4),
        ]
