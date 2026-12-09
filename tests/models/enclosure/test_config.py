import pytest
from pydantic import ValidationError

from forge.models.enclosure.schema import load_config

from .conftest import config
from .test_geometry import build_box, build_lid


class TestConfiguration:
    def test_edge_style_defaults_to_rounded(self):
        assert config().edges.style == "ROUNDED"

    @pytest.mark.parametrize("style", ["ROUNDED", "CHAMFERED"])
    def test_zero_edge_size_is_valid(self, style):
        assert config(edge_style=style, edge_size=0).edges.size == 0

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
        assert config(edge_size=1).edges.size == 1

    def test_rejects_edge_size_above_half_lid_thickness(self):
        with pytest.raises(ValidationError, match="edges.size"):
            config(edge_size=1.001)

    @pytest.mark.parametrize("dimension", ["width", "depth"])
    def test_interior_cavity_requires_positive_offset_core(self, dimension):
        options = dict(
            edge_size=1,
            wall_thickness=4,
            lid_thickness=4,
            lid_boss_diameter=4.2,
            lid_screw_diameter=0.1,
            lid_pilot_allowance=0.05,
            lid_clearance_allowance=0,
        )
        config(**{dimension: 10.002}, **options)
        with pytest.raises(ValidationError, match="interior"):
            config(**{dimension: 10}, **options)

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
        mount = dict(x=3.1, y=8.995, screw_diameter=1, height=5, wall_thickness=0.5, pilot_allowance=0.2, pilot_depth=2)
        with pytest.raises(ValidationError, match="overlap"):
            config(mounts=[mount])

    def test_rejects_cutout_in_floor_edge(self):
        cutout = dict(wall="FRONT", x=40, y=2.5, width=5, height=4, alignment="LOWER_LEFT")
        with pytest.raises(ValidationError, match="edge treatment"):
            config(edge_size=1, cutouts=[cutout])

    def test_loads_example(self):
        cfg = load_config("projects/air-exchanger/config.yaml")
        assert sum(len(c.mounts) for c in cfg.components) == 8
        assert [c.model_dump() for c in cfg.cutouts] == [
            dict(wall="LEFT", x=39.5, y=20, width=15, height=10, alignment="CENTER"),
            dict(wall="BACK", x=81, y=15, width=10, height=10, alignment="CENTER"),
            dict(wall="BACK", x=33.5, y=15, width=25, height=10, alignment="CENTER"),
        ]
        assert (cfg.wall_thickness, cfg.floor.thickness, cfg.lid.thickness, cfg.edges.size) == (3, 3, 4, 2)

    @pytest.mark.parametrize("part", [build_box, build_lid])
    @pytest.mark.parametrize("mutation", ["field", "nested", "list"])
    def test_build_revalidates_mutated_configuration(self, part, mutation):
        cfg = config(
            mounts=[dict(x=50, y=40, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=2)]
        )
        if mutation == "field":
            cfg.padding = -1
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
            (9.5, 4.1, [], "overlap"),
            (50, 4, [dict(wall="FRONT", x=45, y=3, width=10, height=4, alignment="LOWER_LEFT")], "wall"),
        ],
    )
    def test_translated_mount_rejects_wall_boss_and_cutout_intrusions(self, x, y, cutouts, error):
        mount = dict(x=2, y=3, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=2)
        component = dict(x=x + 8, y=y + 4, width=20, depth=10, alignment="CENTER", mounts=[mount | {"y": 1}])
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
        component = dict(x=x + 8, y=y + 4, width=20, depth=10, alignment="CENTER", mounts=[mount | {"y": 1}])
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
    @pytest.mark.parametrize("field,value", [("width", 0), ("alignment", "center"), ("x", float("nan"))])
    def test_build_revalidates_component_mutations(self, part, field, value):
        mount = dict(x=2, y=3, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=2)
        cfg = config(components=[dict(x=40, y=40, width=20, depth=10, alignment="LOWER_LEFT", mounts=[mount])])
        setattr(cfg.components[0], field, value)
        with pytest.raises(ValidationError):
            part(cfg)

    def test_example_mount_hole_positions_and_pattern(self):
        cfg = load_config("projects/air-exchanger/config.yaml")
        assert [(c.x, c.y, c.alignment, c.rotation) for c in cfg.components] == [(0, 0, "LEFT", 0), (94, 0, "LEFT", 90)]
        assert [
            [
                (m.x, m.y, m.screw_diameter, m.height, m.wall_thickness, m.pilot_allowance, m.pilot_depth)
                for m in c.mounts
            ]
            for c in cfg.components
        ] == [
            [
                (2, 2, 2, 5, 1.5, 0.3, 5),
                (81, 2, 2, 5, 1.5, 0.3, 5),
                (2, 37.5, 2, 5, 1.5, 0.3, 5),
                (81, 37.5, 2, 5, 1.5, 0.3, 5),
            ],
            [
                (2, 2, 3, 5, 1.5, 0.5, 5),
                (47, 2, 2, 5, 1.5, 0.3, 5),
                (2, 35, 3, 5, 1.5, 0.5, 5),
                (47, 35, 2, 5, 1.5, 0.3, 5),
            ],
        ]

    def test_example_mount_hole_patterns(self):
        cfg = load_config("projects/air-exchanger/config.yaml")
        m2, m3 = cfg.components
        assert (m2.width, m2.depth) == (83, 39.5)
        assert (
            max(m.x for m in m2.mounts) - min(m.x for m in m2.mounts),
            max(m.y for m in m2.mounts) - min(m.y for m in m2.mounts),
        ) == (79, 35.5)
        assert (m3.width, m3.depth) == (49, 37)
        assert (
            max(m.x for m in m3.mounts) - min(m.x for m in m3.mounts),
            max(m.y for m in m3.mounts) - min(m.y for m in m3.mounts),
        ) == (45, 33)
        assert (cfg.width, cfg.depth, cfg.height) == (161, 79, 30)
        assert m3.x - (m2.x + m2.width) == 11

    def test_example_cutouts_match_planned_physical_locations(self):
        cfg = load_config("projects/air-exchanger/config.yaml")
        left, back10, back25 = cfg.cutouts
        # Stored back x is measured from the wall's outside left edge; the inside view mirrors it.
        assert [cfg.width - c.x for c in (back10, back25)] == [80, 127.5]
        assert [(c.y, c.width, c.height, c.alignment) for c in (back10, back25)] == [
            (15, 10, 10, "CENTER"),
            (15, 25, 10, "CENTER"),
        ]
        # Left cutout is centered across the depth with its bottom at 15 mm.
        assert (left.x, left.y, left.width, left.height, left.alignment) == (cfg.depth / 2, 20, 15, 10, "CENTER")

    def test_example_cutout_overlap_after_shift_is_rejected(self):
        cfg = load_config("projects/air-exchanger/config.yaml")
        cfg.cutouts[2].x = 90
        with pytest.raises(ValidationError, match="overlap"):
            build_box(cfg)


class TestNestedConfiguration:
    def test_nested_models_and_defaults(self):
        from forge.models.enclosure.schema import EdgeConfig, EnclosureConfig, FloorConfig, LidConfig, LidFastenerConfig

        cfg = EnclosureConfig(
            padding=0,
            components=[dict(x=0, y=0, width=96, depth=76, alignment="LOWER_LEFT")],
            height=30,
            wall_thickness=2,
            floor=FloorConfig(thickness=2, min_material_below_pilot=1),
            edges=EdgeConfig(),
            lid=LidConfig(
                thickness=2,
                fastener=LidFastenerConfig(
                    screw_diameter=3, pilot_allowance=0.5, pilot_depth=8, clearance_allowance=0.3, boss_diameter=8
                ),
            ),
        )
        assert cfg.edges.model_dump() == {"style": "ROUNDED", "size": 0}

    @pytest.mark.parametrize(
        "section,field,value,location",
        [
            ("floor", "thickness", -1, ("floor", "thickness")),
            ("edges", "style", "SQUARE", ("edges", "style")),
            ("lid", "thickness", -1, ("lid", "thickness")),
            ("fastener", "clearance_allowance", -1, ("lid", "fastener", "clearance_allowance")),
        ],
    )
    def test_construction_rejects_mutated_nested_instances(self, section, field, value, location):
        from forge.models.enclosure.schema import EnclosureConfig

        cfg = config()
        target = cfg.lid.fastener if section == "fastener" else getattr(cfg, section)
        setattr(target, field, value)
        values = cfg.model_dump() | {"floor": cfg.floor, "edges": cfg.edges, "lid": cfg.lid}
        with pytest.raises(ValidationError) as exc:
            EnclosureConfig(**values)
        assert [error["loc"] for error in exc.value.errors()] == [location]

    def test_rejects_flat_fields_and_unknown_nested_fields(self):
        cfg = config().model_dump()
        with pytest.raises(ValidationError):
            type(config()).model_validate(cfg | {"floor_thickness": 2})
        cfg["floor"]["unexpected"] = 1
        with pytest.raises(ValidationError):
            type(config()).model_validate(cfg)

    @pytest.mark.parametrize("part", [build_box, build_lid])
    @pytest.mark.parametrize(
        "section,field,value",
        [("floor", "min_material_below_pilot", 3), ("edges", "size", -1), ("fastener", "pilot_allowance", 3)],
    )
    def test_revalidates_nested_mutation(self, part, section, field, value):
        cfg = config()
        target = cfg.lid.fastener if section == "fastener" else getattr(cfg, section)
        setattr(target, field, value)
        with pytest.raises(ValidationError):
            part(cfg)

    def test_floor_minimum_limits_both_pilot_types(self):
        mount = dict(x=50, y=40, screw_diameter=2, height=5, wall_thickness=1, pilot_allowance=0.3, pilot_depth=6)
        config(mounts=[mount], min_floor_thickness=1, lid_pilot_depth=29)
        with pytest.raises(ValidationError):
            config(mounts=[mount | {"pilot_depth": 6.01}])
        with pytest.raises(ValidationError):
            config(lid_pilot_depth=29.01)


class TestBossSupport:
    @pytest.mark.parametrize("style", ["ROUNDED", "CHAMFERED"])
    def test_rejects_pilot_support_removed_by_bottom_edge(self, style):
        with pytest.raises(ValidationError, match="supporting material"):
            config(
                wall_thickness=2,
                edge_style=style,
                edge_size=1,
                lid_boss_diameter=5,
                lid_pilot_depth=29.9,
                min_floor_thickness=0.1,
            )

    def test_rejects_lid_clearance_hole_on_treated_edge(self):
        with pytest.raises(ValidationError, match="clearance holes"):
            config(edge_size=1, lid_boss_diameter=5.2, lid_clearance_allowance=0.4)


class TestLayoutValidation:
    def test_large_anchor_preserves_single_footprint_dimensions(self):
        cfg = load_config("projects/air-exchanger/config.yaml")
        component = dict(x=0, y=0, width=20, depth=10, alignment="CENTER")
        # The example cutouts only fit the example layout.
        origin = type(cfg).model_validate(cfg.model_dump() | {"components": [component], "cutouts": []})
        shifted = type(cfg).model_validate(
            cfg.model_dump() | {"components": [component | {"x": 1e20, "y": 1e20}], "cutouts": []}
        )
        assert (shifted.width, shifted.depth) == (origin.width, origin.depth)

    @pytest.mark.parametrize(
        "components,padding",
        [
            (
                [
                    dict(x=-1e308, y=0, width=20, depth=10, alignment="CENTER"),
                    dict(x=1e308, y=0, width=20, depth=10, alignment="CENTER"),
                ],
                0,
            ),
            ([dict(x=0, y=0, width=1.7e308, depth=1.7e308, rotation=45, alignment="CENTER")], 0),
            ([dict(x=0, y=0, width=20, depth=10, alignment="CENTER")], 1e308),
        ],
    )
    def test_overflowed_layout_is_rejected(self, components, padding):
        cfg = load_config("projects/air-exchanger/config.yaml")
        with pytest.raises(ValidationError, match="finite"):
            type(cfg).model_validate(cfg.model_dump() | {"components": components, "padding": padding})

    @pytest.mark.parametrize("part", [build_box, build_lid])
    def test_invalid_mutated_layout_is_rejected_by_builders(self, part):
        cfg = load_config("projects/air-exchanger/config.yaml")
        cfg.components[0].rotation = float("inf")
        with pytest.raises(ValidationError):
            part(cfg)
