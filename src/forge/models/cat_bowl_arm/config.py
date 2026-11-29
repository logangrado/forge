import math

from pydantic import BaseModel


class Params(BaseModel):
    # Base plate
    base_diameter: float = 30.5
    base_thickness: float = 4.0
    flat_edge_dist: float = 8.5  # hinge center to +y flat edge (mm)
    base_bulge_r: float = 5.0  # radius of hull circle producing retainer-pin-side bulge

    # Hinge post
    hinge_post_od: float = 3.8  # hole_d + 2 × 0.8 mm wall (2 printer passes at 0.4 mm)
    hinge_post_hole_d: float = 2.2  # 2 mm pin + 0.1 mm clearance each side
    hinge_post_h: float = 14.4

    # Retainer pin — three stacked cylinders: bottom, waist, top
    retainer_pin_dist: float = 12.95  # center-to-center from hinge post
    retainer_pin_angle: float = -145.0  # degrees from +x axis; negative = clockwise
    retainer_bottom_h: float = 5.5
    retainer_bottom_d: float = 5.6
    retainer_waist_h: float = 5.8
    retainer_waist_d: float = 3.0
    retainer_waist_min_h: float = 5.0  # minimum straight waist height (actuator arm needs ≥5 mm)
    retainer_top_d: float = 6.9
    # retainer_top_h is derived; cone starts after retainer_waist_min_h

    # Bridge (hull of two circles, extruded; sits flush with tops of both posts)
    bridge_thickness: float = 3.0
    bridge_retainer_d: float = 6.8  # bridge circle diameter at the retainer pin

    # Arm
    arm_width: float = 5.5
    arm_nub_center_x: float = 57.65  # nub center x from hinge center
    arm_l_total_h: float = 9.0  # arm top edge to bottom of L-bend
    arm_nub_dist_from_top: float = 7.0  # nub center y-distance from arm top edge
    arm_corner_r: float = 1.5  # XY corner rounding radius for inner L corners
    arm_l_outer_r: float = 2.0  # XY rounding radius for the outer L bend corner

    # Arm tip nub: narrow stem + wider cap (both vertical cylinders)
    arm_nub_stem_d: float = 3.0
    arm_nub_stem_h: float = 5.0
    arm_nub_cap_d: float = 5.0
    arm_nub_cap_h: float = 1.5

    # Underside spacing nub (modeled here; print as a separate part)
    spacing_nub_h: float = 3.0

    # Chamfer applied to arm edges via BOSL2 offset_sweep
    chamfer: float = 0.3

    @property
    def retainer_top_h(self) -> float:
        return self.hinge_post_h - self.retainer_bottom_h - self.retainer_waist_h

    @property
    def retainer_pin_xy(self) -> tuple[float, float]:
        angle_rad = math.radians(self.retainer_pin_angle)
        return (
            self.retainer_pin_dist * math.cos(angle_rad),
            self.retainer_pin_dist * math.sin(angle_rad),
        )
