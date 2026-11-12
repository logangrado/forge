from math import cos, hypot, isfinite, radians, sin, sqrt
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]
NonNegative = Annotated[float, Field(ge=0, allow_inf_nan=False)]
# Placement clearance is independent of the small Boolean overlap used in geometry.
CLEARANCE = 0.01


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


def fastener_positions(width, depth, wall, diameter):
    offset = diameter / 2
    return ((offset, offset), (width - offset, offset), (offset, depth - offset), (width - offset, depth - offset))


def aligned_bounds(c, height, width=None):
    width = c.width if width is None else width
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
        c.x - width * horizontal,
        c.y - height * vertical,
        c.x + width * (1 - horizontal),
        c.y + height * (1 - vertical),
    )


def cutout_bounds(c):
    return aligned_bounds(c, c.height)


def component_bounds(component, origin=(0, 0)):
    component = component.model_copy(update={"x": component.x - origin[0], "y": component.y - origin[1]})
    angle = radians(component.rotation % 360)
    cosine, sine = cos(angle), sin(angle)
    corners = [
        (x * cosine - y * sine, x * sine + y * cosine) for x in (0, component.width) for y in (0, component.depth)
    ]
    min_x = min(x for x, _ in corners)
    min_y = min(y for _, y in corners)
    width = max(x for x, _ in corners) - min_x
    depth = max(y for _, y in corners) - min_y
    bounds = aligned_bounds(component, depth, width)
    if not all(isfinite(value) for value in (*bounds, min_x, min_y, width, depth)):
        raise ValueError("component bounds must be finite")
    return bounds, min_x, min_y, cosine, sine


def layout_bounds(components):
    origin = (components[0].x, components[0].y)
    bounds = [component_bounds(c, origin)[0] for c in components]
    return (min(b[0] for b in bounds), min(b[1] for b in bounds), max(b[2] for b in bounds), max(b[3] for b in bounds))


def resolved_mounts(config):
    origin_x, origin_y, _, _ = layout_bounds(config.components)
    offset = config.wall_thickness + config.padding
    origin = (config.components[0].x, config.components[0].y)
    for component in config.components:
        (x, y, _, _), min_x, min_y, cosine, sine = component_bounds(component, origin)
        for mount in component.mounts:
            yield (
                x - origin_x + offset + mount.x * cosine - mount.y * sine - min_x,
                y - origin_y + offset + mount.x * sine + mount.y * cosine - min_y,
                mount,
            )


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


class LidConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", revalidate_instances="always")
    thickness: Positive
    fastener: LidFastenerConfig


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
        w, d, h, wall, floor = self.width, self.depth, self.height, self.wall_thickness, self.floor.thickness
        if not isfinite(w) or not isfinite(d):
            raise ValueError("layout dimensions must be finite")
        if 2 * wall >= min(w, d) or floor >= h or self.floor.min_material_below_pilot > floor:
            raise ValueError("walls and floor must leave interior space and minimum floor material")
        if self.edges.size > min(wall, floor, self.lid.thickness / 2):
            raise ValueError("edges.size must not exceed wall or floor thickness or half lid thickness")
        if self.edges.size and 2 * self.edges.size >= min(w - 2 * wall, d - 2 * wall):
            raise ValueError("edges.size must be less than half the interior width and depth")
        pilot = self.lid.fastener.screw_diameter - self.lid.fastener.pilot_allowance
        if (
            pilot <= 0
            or self.lid.fastener.boss_diameter < self.lid.fastener.screw_diameter + 2
            or self.lid.fastener.screw_diameter + self.lid.fastener.clearance_allowance
            >= self.lid.fastener.boss_diameter
        ):
            raise ValueError("lid pilot must be positive and boss needs at least 1 mm radial material")
        if self.lid.fastener.pilot_depth > h - self.floor.min_material_below_pilot:
            raise ValueError("lid boss pilot depth is invalid")
        r = self.lid.fastener.boss_diameter / 2
        positions = fastener_positions(w, d, wall, self.lid.fastener.boss_diameter)
        support_radius = self.lid.fastener.screw_diameter / 2 + 1
        if r < support_radius or 2 * r - sqrt(2) * support_radius < self.edges.size:
            raise ValueError("lid boss pilot needs supporting material at the outside corner")
        bottom_z = h - self.lid.fastener.pilot_depth
        if self.edges.size and bottom_z < self.edges.size:
            edge = self.edges.size
            inset = edge - sqrt(edge**2 - (edge - bottom_z) ** 2) if self.edges.style == "ROUNDED" else edge - bottom_z
            if r - support_radius < inset:
                raise ValueError("lid boss pilot needs supporting material at the bottom edge")
        if (
            self.edges.size
            and self.edges.size
            >= positions[0][0] - (self.lid.fastener.screw_diameter + self.lid.fastener.clearance_allowance) / 2
        ):
            raise ValueError("edges.size must leave lid clearance holes on the flat mating face")
        features = []
        for x, y in positions:
            if x - r < 0 or y - r < 0 or x + r > w or y + r > d:
                raise ValueError("lid boss outside box")
            features.append((x, y, r, h))
        for x, y, m in resolved_mounts(self):
            radius = m.screw_diameter / 2 + m.wall_thickness
            if (
                x - radius < wall + self.edges.size + CLEARANCE
                or x + radius > w - wall - self.edges.size - CLEARANCE
                or y - radius < wall + self.edges.size + CLEARANCE
                or y + radius > d - wall - self.edges.size - CLEARANCE
            ):
                raise ValueError("mount outside interior or too close to wall")
            if floor + m.height > h or m.pilot_depth > floor + m.height - self.floor.min_material_below_pilot:
                raise ValueError("mount height or pilot depth exceeds available material")
            features.append((x, y, radius, floor + m.height))
        for i, (x, y, radius, _) in enumerate(features):
            for x2, y2, r2, _ in features[:i]:
                if hypot(x - x2, y - y2) < radius + r2 + CLEARANCE:
                    raise ValueError("mounts and lid bosses must not overlap")
        for x, y, m in resolved_mounts(self):
            radius = m.screw_diameter / 2 + m.wall_thickness + CLEARANCE
            for bx, by in positions:
                left, right = sorted((wall if bx < w / 2 else w - wall, bx))
                bottom, top = sorted((wall if by < d / 2 else d - wall, by))
                rectangles = ((left, bottom, right, top), (left, by - r, right, by + r), (bx - r, bottom, bx + r, top))
                for x1, y1, x2, y2 in rectangles:
                    if hypot(max(x1 - x, 0, x - x2), max(y1 - y, 0, y - y2)) < radius:
                        raise ValueError("mounts and lid bosses must not overlap")
        self._validate_cutouts(features)
        return self

    def _validate_cutouts(self, features):
        w, d, h, wall, floor = self.width, self.depth, self.height, self.wall_thickness, self.floor.thickness
        rectangles = []
        for c in self.cutouts:
            a, z, b, top = cutout_bounds(c)
            length = w if c.wall in ("FRONT", "BACK") else d
            if a < wall + CLEARANCE or b > length - wall - CLEARANCE or z < floor + CLEARANCE or top > h - CLEARANCE:
                raise ValueError("cutout intersects floor, rim, or wall edge")
            if self.edges.size and (
                a < wall + self.edges.size + CLEARANCE
                or b > length - wall - self.edges.size - CLEARANCE
                or z < floor + self.edges.size + CLEARANCE
            ):
                raise ValueError("cutout intersects edge treatment")
            offset = fastener_positions(w, d, wall, self.lid.fastener.boss_diameter)[0][0]
            if (
                a < offset + self.lid.fastener.boss_diameter / 2 + CLEARANCE
                or b > length - offset - self.lid.fastener.boss_diameter / 2 - CLEARANCE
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
