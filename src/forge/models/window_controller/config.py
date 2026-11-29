import math
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Finite = Annotated[float, Field(allow_inf_nan=False)]


class Dimensions(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Housing(Dimensions):
    width: Positive = 136
    depth: Positive = 50
    short_height: Positive = 15
    angle: Annotated[float, Field(gt=0, lt=90, allow_inf_nan=False)] = 45
    end_wall: Positive = 3
    side_rail: Positive = 3
    pad_width: Positive = 9
    pad_margin: Positive = 1
    support_angle: Annotated[float, Field(gt=0, lt=90, allow_inf_nan=False)] = 45
    floor: Positive = 3
    extension_width: Positive = 10
    extension_length: Positive = 26
    extension_height: Positive = 4

    @property
    def height(self) -> float:
        return self.short_height + self.depth * math.tan(math.radians(self.angle))

    @model_validator(mode="after")
    def validate_interior(self) -> Self:
        if 2 * max(self.side_rail, self.pad_width) >= self.width or 2 * self.end_wall >= self.depth:
            raise ValueError("Walls must leave room for an interior")
        if self.floor >= self.short_height:
            raise ValueError("Floor must be below the short wall")
        return self


class Perfboard(Dimensions):
    width: Positive = 88
    height: Positive = 51
    hole_spacing_x: Positive = 79
    hole_spacing_z: Positive = 35.5
    floor_clearance: Positive = 1
    standoff_height: Positive = 5
    boss_diameter: Positive = 4.7
    pilot_diameter: Positive = 1.7
    pilot_depth: Positive = 5


class Panel(Dimensions):
    thickness: Positive = 3
    shelf_position: Positive = 45
    shelf_thickness: Positive = 4
    shelf_height: Positive = 35
    shelf_motor_side_length: Positive = 80
    shelf_screw_clearance_diameter: Positive = 3.4
    shaft_x: Finite = -24.5
    shaft_height: Positive = 21
    shaft_opening_diameter: Positive = 12
    gusset_width: Positive = 4
    gusset_x_offset: Finite = -21
    gusset_length: Positive = 25.1
    gusset_height: Positive = 25

    @property
    def shelf_left_x(self) -> float:
        return self.shaft_x + self.gusset_x_offset

    @property
    def shelf_right_x(self) -> float:
        return self.shelf_left_x + self.gusset_width + self.shelf_motor_side_length


class Openings(Dimensions):
    jack_y: Positive = 27
    jack_z: Positive = 15
    jack_diameter: Positive = 8
    jack_outer_diameter: Positive = 10
    button_y: Positive = 18
    button_z: Positive = 22
    button_diameter: Positive = 12
    button_outer_diameter: Positive = 18
    notch_t: Positive = 28
    notch_length: Positive = 10
    notch_height: Positive = 5


class MotorShaft(Dimensions):
    diameter: Positive = 6
    flat_to_opposite: Positive = 4.5
    projection_estimate: Positive = 12

    @model_validator(mode="after")
    def validate_flat(self) -> Self:
        if self.flat_to_opposite >= self.diameter:
            raise ValueError("D flat must intersect the shaft")
        return self


class MotorBoltPattern(Dimensions):
    x_offsets: tuple[Finite, Finite] = (-9, 24)
    z_offsets: tuple[Finite, Finite] = (-8.5, 10)

    @model_validator(mode="after")
    def validate_offsets(self) -> Self:
        if self.x_offsets[0] >= self.x_offsets[1] or self.z_offsets[0] >= self.z_offsets[1]:
            raise ValueError("Bolt offsets must be ordered and distinct")
        return self


class Motor(Dimensions):
    envelope_length: Positive = 78
    envelope_height: Positive = 32
    envelope_negative_x_from_shaft: Positive = 14.5
    envelope_below_shaft: Positive = 17
    shaft: MotorShaft = Field(default_factory=MotorShaft)
    bolt_pattern: MotorBoltPattern = Field(default_factory=MotorBoltPattern)

    @model_validator(mode="after")
    def validate_envelope(self) -> Self:
        if (
            self.envelope_negative_x_from_shaft >= self.envelope_length
            or self.envelope_below_shaft >= self.envelope_height
        ):
            raise ValueError("Shaft must lie within motor envelope")
        return self


class PanelFasteners(Dimensions):
    side_inset: Positive = 5
    top_inset: Positive = 15
    bottom_inset: Positive = 6
    clearance_diameter: Positive = 3.4
    pilot_diameter: Positive = 2.5
    pilot_depth: Positive = 6


class Restraint(Dimensions):
    attachment_height: Positive = 12
    attachment_diameter: Positive = 3.4
    attachment_pilot_diameter: Positive = 2.5
    attachment_pilot_depth: Positive = 8
    crossbar_thickness: Positive = 6
    crossbar_height: Positive = 20
    arm_width: Positive = 20
    arm_length: Positive = 37
    arm_thickness: Positive = 6
    rail_depth: Positive = 85
    rail_thickness: Positive = 6
    rail_hole_upper_depth: Positive = 70
    rail_hole_lower_depth: Positive = 80
    rail_pilot_diameter: Positive = 2.5
    jaw_bottom_depth: Positive = 95
    jaw_height: Positive = 35
    jaw_thickness: Positive = 6
    foot_length: Positive = 28
    foot_thickness: Positive = 4
    foot_bottom_depth: Positive = 96.35
    slot_travel: Positive = 10
    slot_diameter: Positive = 3.4


class Interfaces(Dimensions):
    panel_fasteners: PanelFasteners = Field(default_factory=PanelFasteners)
    restraint: Restraint = Field(default_factory=Restraint)


class Crank(Dimensions):
    tip_diameter: Positive = 9.3
    tooth_count: Annotated[int, Field(gt=0)] = 12
    tooth_width: Positive = 1
    tooth_depth: Positive = 0.6
    exposed_length_estimate: Positive = 9

    @model_validator(mode="after")
    def validate_teeth(self) -> Self:
        if 2 * self.tooth_depth >= self.tip_diameter:
            raise ValueError("Crank teeth must leave a positive root")
        return self


class Coupling(Dimensions):
    motor_socket_depth: Positive = 12
    crank_socket_depth: Positive = 11
    shaft_tip_gap: Positive = 8
    motor_clearance: Positive = 0.2
    crank_clearance: Positive = 0.2
    diameter: Positive = 22
    motor_end_diameter: Positive = 20
    taper_length: Positive = 4
    entrance_relief_depth: Positive = 2
    pilot_diameter: Positive = 2.5

    @property
    def length(self) -> float:
        return self.motor_socket_depth + self.shaft_tip_gap + self.crank_socket_depth

    @model_validator(mode="after")
    def validate_depths(self) -> Self:
        if self.entrance_relief_depth >= self.crank_socket_depth or self.taper_length >= self.length:
            raise ValueError("Relief and taper must fit the coupling")
        return self


class Config(Dimensions):
    exterior_radius: Positive = 2
    upper_profile_radius: Positive = 2
    housing: Housing = Field(default_factory=Housing)
    perfboard: Perfboard = Field(default_factory=Perfboard)
    panel: Panel = Field(default_factory=Panel)
    openings: Openings = Field(default_factory=Openings)
    motor: Motor = Field(default_factory=Motor)
    interfaces: Interfaces = Field(default_factory=Interfaces)
    crank: Crank = Field(default_factory=Crank)
    coupling: Coupling = Field(default_factory=Coupling)

    @property
    def perfboard_standoff_centers(self) -> tuple[tuple[float, float], ...]:
        board = self.perfboard
        center_z = self.housing.floor + board.floor_clearance + board.height / 2
        return tuple(
            (x, center_z + z)
            for x in (-board.hole_spacing_x / 2, board.hole_spacing_x / 2)
            for z in (-board.hole_spacing_z / 2, board.hole_spacing_z / 2)
        )

    @property
    def panel_width(self) -> float:
        return self.housing.width

    @property
    def panel_length(self) -> float:
        return self.housing.depth / math.cos(math.radians(self.housing.angle))

    @property
    def panel_fastener_centers(self) -> tuple[tuple[float, float], ...]:
        fasteners = self.interfaces.panel_fasteners
        x = self.panel_width / 2 - fasteners.side_inset
        return tuple(
            (side, end) for side in (-x, x) for end in (fasteners.top_inset, self.panel_length - fasteners.bottom_inset)
        )

    @property
    def shelf_hole_centers(self) -> tuple[tuple[float, float], ...]:
        pattern = self.motor.bolt_pattern
        return tuple(
            (self.panel.shaft_x + x, self.panel.shaft_height + z) for x in pattern.x_offsets for z in pattern.z_offsets
        )

    @property
    def restraint_attachment_centers(self) -> tuple[tuple[float, float], ...]:
        restraint = self.interfaces.restraint
        x = (self.housing.width - self.housing.pad_width) / 2
        return ((-x, restraint.attachment_height), (x, restraint.attachment_height))

    @property
    def restraint_arm_centers(self) -> tuple[float, float]:
        x = (self.housing.width - self.interfaces.restraint.arm_width) / 2
        return (-x, x)

    @property
    def motor_socket_diameter(self) -> float:
        return self.motor.shaft.diameter + 2 * self.coupling.motor_clearance

    @property
    def motor_socket_flat_to_opposite(self) -> float:
        return self.motor.shaft.flat_to_opposite + 2 * self.coupling.motor_clearance

    @property
    def crank_root_diameter(self) -> float:
        return self.crank.tip_diameter - 2 * self.crank.tooth_depth

    @property
    def crank_socket_relief_diameter(self) -> float:
        return self.crank.tip_diameter + 2 * self.coupling.crank_clearance
