from math import hypot
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]
NonNegative = Annotated[float, Field(ge=0, allow_inf_nan=False)]
# Placement clearance is independent of the small Boolean overlap used in geometry.
CLEARANCE = 0.01
BOSS_WALL_OVERLAP = 0.5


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
    x: NonNegative
    y: NonNegative
    width: Positive
    depth: Positive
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


def fastener_positions(width, depth, wall, diameter):
    offset = wall + diameter / 2 - BOSS_WALL_OVERLAP
    return ((offset, offset), (width - offset, offset), (offset, depth - offset), (width - offset, depth - offset))


def aligned_bounds(c, height):
    horizontal = (
        0
        if c.alignment in ("LEFT", "UPPER_LEFT", "LOWER_LEFT")
        else (1 if c.alignment in ("RIGHT", "UPPER_RIGHT", "LOWER_RIGHT") else 0.5)
    )
    vertical = (
        0
        if c.alignment in ("BOTTOM", "LOWER_LEFT", "LOWER_RIGHT")
        else (1 if c.alignment in ("TOP", "UPPER_LEFT", "UPPER_RIGHT") else 0.5)
    )
    return (
        c.x - c.width * horizontal,
        c.y - height * vertical,
        c.x + c.width * (1 - horizontal),
        c.y + height * (1 - vertical),
    )


def cutout_bounds(c):
    return aligned_bounds(c, c.height)


def resolved_mounts(components):
    for component in components:
        x, y, _, _ = aligned_bounds(component, component.depth)
        for mount in component.mounts:
            yield x + mount.x, y + mount.y, mount


class EnclosureConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    width: Positive
    depth: Positive
    height: Positive
    wall_thickness: Positive
    floor_thickness: Positive
    lid_thickness: Positive
    lid_screw_diameter: Positive
    lid_pilot_allowance: NonNegative
    lid_clearance_allowance: NonNegative
    lid_boss_diameter: Positive
    lid_pilot_depth: Positive
    min_floor_thickness: Positive
    edge_style: Literal["ROUNDED", "CHAMFERED"] = "ROUNDED"
    edge_size: NonNegative = 0
    components: list[ComponentConfig] = Field(default_factory=list)
    cutouts: list[CutoutConfig] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_placement(self):
        w, d, h, wall, floor = self.width, self.depth, self.height, self.wall_thickness, self.floor_thickness
        if 2 * wall >= min(w, d) or floor >= h or self.min_floor_thickness > floor:
            raise ValueError("walls and floor must leave interior space and minimum floor material")
        if self.edge_size > min(wall, floor, self.lid_thickness / 2):
            raise ValueError("edge_size must not exceed wall or floor thickness or half lid thickness")
        if self.edge_size and 2 * self.edge_size >= min(w - 2 * wall, d - 2 * wall):
            raise ValueError("edge_size must be less than half the interior width and depth")
        pilot = self.lid_screw_diameter - self.lid_pilot_allowance
        if (
            pilot <= 0
            or self.lid_boss_diameter < self.lid_screw_diameter + 2
            or self.lid_screw_diameter + self.lid_clearance_allowance >= self.lid_boss_diameter
        ):
            raise ValueError("lid pilot must be positive and boss needs at least 1 mm radial material")
        if wall < BOSS_WALL_OVERLAP or self.lid_pilot_depth > h - self.min_floor_thickness:
            raise ValueError("lid boss wall overlap or pilot depth is invalid")
        r = self.lid_boss_diameter / 2
        positions = fastener_positions(w, d, wall, self.lid_boss_diameter)
        if (
            positions[0][0] - self.lid_screw_diameter / 2 <= wall
            or positions[0][1] - self.lid_screw_diameter / 2 <= wall
        ):
            raise ValueError("lid boss pilot needs interior material")
        if (
            self.edge_size
            and self.edge_size >= positions[0][0] - (self.lid_screw_diameter + self.lid_clearance_allowance) / 2
        ):
            raise ValueError("edge_size must leave lid clearance holes on the flat mating face")
        features = []
        for x, y in positions:
            if x - r < 0 or y - r < 0 or x + r > w or y + r > d:
                raise ValueError("lid boss outside box")
            features.append((x, y, r, h))
        for x, y, m in resolved_mounts(self.components):
            radius = m.screw_diameter / 2 + m.wall_thickness
            if (
                x - radius < wall + self.edge_size + CLEARANCE
                or x + radius > w - wall - self.edge_size - CLEARANCE
                or y - radius < wall + self.edge_size + CLEARANCE
                or y + radius > d - wall - self.edge_size - CLEARANCE
            ):
                raise ValueError("mount outside interior or too close to wall")
            if floor + m.height > h or m.pilot_depth > floor + m.height - self.min_floor_thickness:
                raise ValueError("mount height or pilot depth exceeds available material")
            features.append((x, y, radius, floor + m.height))
        for i, (x, y, radius, _) in enumerate(features):
            for x2, y2, r2, _ in features[:i]:
                if hypot(x - x2, y - y2) < radius + r2 + CLEARANCE:
                    raise ValueError("mounts and lid bosses must not overlap")
        for x, y, m in resolved_mounts(self.components):
            radius = m.screw_diameter / 2 + m.wall_thickness + CLEARANCE
            for bx, by in positions:
                left, right = (wall, bx) if bx < w / 2 else (bx, w - wall)
                bottom, top = (wall, by) if by < d / 2 else (by, d - wall)
                rectangles = ((left, bottom, right, top), (left, by - r, right, by + r), (bx - r, bottom, bx + r, top))
                for x1, y1, x2, y2 in rectangles:
                    if hypot(max(x1 - x, 0, x - x2), max(y1 - y, 0, y - y2)) < radius:
                        raise ValueError("mounts and lid bosses must not overlap")
        self._validate_cutouts(features)
        return self

    def _validate_cutouts(self, features):
        w, d, h, wall, floor = self.width, self.depth, self.height, self.wall_thickness, self.floor_thickness
        rectangles = []
        for c in self.cutouts:
            a, z, b, top = cutout_bounds(c)
            length = w if c.wall in ("FRONT", "BACK") else d
            if a < wall + CLEARANCE or b > length - wall - CLEARANCE or z < floor + CLEARANCE or top > h - CLEARANCE:
                raise ValueError("cutout intersects floor, rim, or wall edge")
            if self.edge_size and (
                a < wall + self.edge_size + CLEARANCE
                or b > length - wall - self.edge_size - CLEARANCE
                or z < floor + self.edge_size + CLEARANCE
            ):
                raise ValueError("cutout intersects edge treatment")
            offset = fastener_positions(w, d, wall, self.lid_boss_diameter)[0][0]
            if (
                a < offset + self.lid_boss_diameter / 2 + CLEARANCE
                or b > length - offset - self.lid_boss_diameter / 2 - CLEARANCE
            ):
                raise ValueError("cutout intersects lid boss")
            for x, y, radius, feature_top in features:
                horizontal = x if c.wall == "FRONT" else w - x if c.wall == "BACK" else d - y if c.wall == "LEFT" else y
                distance = y if c.wall == "FRONT" else d - y if c.wall == "BACK" else x if c.wall == "LEFT" else w - x
                if (
                    distance < wall + radius + CLEARANCE
                    and a < horizontal + radius + CLEARANCE
                    and b > horizontal - radius - CLEARANCE
                    and z < feature_top + CLEARANCE
                ):
                    raise ValueError("cutout intersects mount or lid boss")
            for wall_name, a2, z2, b2, top2 in rectangles:
                if (
                    c.wall == wall_name
                    and a < b2 + CLEARANCE
                    and b > a2 - CLEARANCE
                    and z < top2 + CLEARANCE
                    and top > z2 - CLEARANCE
                ):
                    raise ValueError("cutouts overlap")
            rectangles.append((c.wall, a, z, b, top))


def load_config(path: str | Path) -> EnclosureConfig:
    with Path(path).open() as stream:
        return EnclosureConfig.model_validate(yaml.safe_load(stream))
