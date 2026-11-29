import math

from build123d import Align, Box, Cylinder, Part, Plane, Pos, Rot

from forge.boss import wall_connected_boss
from forge.models.window_controller.config import Config


def panel_boss(config: Config, x: float, t: float) -> tuple[Part, Cylinder, Box | None, Plane]:
    """Build the panel boss and its web at a fastener center."""
    h, f = config.housing, config.interfaces.panel_fasteners
    angle = math.radians(h.angle)
    cylinder = (
        Pos(x, t * math.cos(angle), h.height - t * math.sin(angle))
        * Rot(-h.angle, 0, 0)
        * Cylinder(h.pad_width / 2, f.pilot_depth + h.pad_margin, align=(Align.CENTER, Align.CENTER, Align.MAX))
    )
    side = math.copysign(1, x)
    wall = Plane(origin=(side * (h.width / 2 - h.side_rail), 0, 0), z_dir=(-side, 0, 0))
    boss, web = wall_connected_boss(cylinder, wall)
    return boss, cylinder, web, wall
