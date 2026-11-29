from pydantic import Field

from forge.enclosure.config import (
    ComponentConfig,
    EnclosureConfig,
    FloorConfig,
    LidConfig,
    LidFastenerConfig,
    NonNegative,
    Positive,
)


class Config(EnclosureConfig):
    """Defaultable enclosure configuration with neutral generic dimensions."""

    height: Positive = 40
    wall_thickness: Positive = 2
    padding: NonNegative = 2
    floor: FloorConfig = Field(default_factory=lambda: FloorConfig(thickness=2, min_material_below_pilot=1))
    lid: LidConfig = Field(
        default_factory=lambda: LidConfig(
            thickness=3,
            fastener=LidFastenerConfig(
                screw_diameter=3, pilot_allowance=0.5, pilot_depth=5, clearance_allowance=0.3, boss_diameter=7
            ),
        )
    )
    components: list[ComponentConfig] = Field(
        default_factory=lambda: [ComponentConfig(x=0, y=0, width=20, depth=20, alignment="CENTER")]
    )
