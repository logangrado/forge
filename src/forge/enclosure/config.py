from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .layout import layout_bounds
from .validation import validate_placement

Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]
NonNegative = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class MountConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    x: NonNegative
    y: NonNegative
    screw_diameter: Positive
    height: Positive
    wall_thickness: Positive
    pilot_allowance: NonNegative
    pilot_depth: Positive

    @model_validator(mode="after")
    def validate_pilot(self):
        if self.pilot_allowance >= self.screw_diameter:
            raise ValueError("mount pilot diameter must be positive")
        return self


Alignment = Literal[
    "CENTER", "TOP", "BOTTOM", "LEFT", "RIGHT", "UPPER_LEFT", "UPPER_RIGHT", "LOWER_LEFT", "LOWER_RIGHT"
]


class ComponentConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    x: Annotated[float, Field(allow_inf_nan=False)]
    y: Annotated[float, Field(allow_inf_nan=False)]
    width: Positive
    depth: Positive
    rotation: Annotated[float, Field(allow_inf_nan=False)] = 0
    alignment: Alignment
    mounts: list[MountConfig] = Field(default_factory=list)


class CutoutConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    wall: Literal["FRONT", "BACK", "LEFT", "RIGHT"]
    x: NonNegative
    y: NonNegative
    width: Positive
    height: Positive
    alignment: Alignment


class FloorConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", revalidate_instances="always")
    thickness: Positive
    min_material_below_pilot: Positive


class EdgeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", revalidate_instances="always")
    style: Literal["ROUNDED", "CHAMFERED"] = "ROUNDED"
    size: NonNegative = 0


class LidFastenerConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", revalidate_instances="always")
    screw_diameter: Positive
    pilot_allowance: NonNegative
    pilot_depth: Positive
    clearance_allowance: NonNegative
    boss_diameter: Positive


class LidRegistrationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", revalidate_instances="always")
    depth: Positive
    thickness: Positive
    clearance: NonNegative


class LidConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", revalidate_instances="always")
    thickness: Positive
    fastener: LidFastenerConfig
    registration: LidRegistrationConfig | None = None


class EnclosureConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    height: Positive
    wall_thickness: Positive
    padding: NonNegative
    floor: FloorConfig
    edges: EdgeConfig = Field(default_factory=EdgeConfig)
    lid: LidConfig
    components: list[ComponentConfig] = Field(min_length=1)
    cutouts: list[CutoutConfig] = Field(default_factory=list)

    @property
    def width(self):
        x1, _, x2, _ = layout_bounds(self.components)
        return x2 - x1 + 2 * (self.padding + self.wall_thickness)

    @property
    def depth(self):
        _, y1, _, y2 = layout_bounds(self.components)
        return y2 - y1 + 2 * (self.padding + self.wall_thickness)

    @model_validator(mode="after")
    def validate_placement(self):
        return validate_placement(self)


def load_config(path: str | Path) -> EnclosureConfig:
    with Path(path).open() as stream:
        return EnclosureConfig.model_validate(yaml.safe_load(stream))
