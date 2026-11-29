from build123d import Part, Pos, Rot

from forge.models.window_controller.bracket import build_bracket_assembly
from forge.models.window_controller.config import Config
from forge.models.window_controller.coupling import build_coupling
from forge.models.window_controller.foot import build_foot_assembly
from forge.models.window_controller.housing import build_housing
from forge.models.window_controller.panel import build_panel

PART_NAMES = ("housing", "panel", "bracket", "left_foot", "right_foot", "coupling")


def build(config: Config = Config()) -> tuple[Part, ...]:
    """Return separate mated parts with the coupling touching the downstream shelf face.

    The estimated 12 mm shaft projection starts at the roomward shelf face;
    with the default 4 mm shelf, 8 mm enters the motor socket.
    """
    p = config.panel
    transform = Pos(0, 0, config.housing.height) * Rot(-config.housing.angle, 0, 0)
    panel = transform * build_panel(config)
    socket_start = p.shelf_position + p.shelf_thickness / 2
    coupling = transform * Pos(p.shaft_x, socket_start, p.shaft_height) * Rot(-90, 0, 0) * build_coupling(config)
    foot = build_foot_assembly(config)
    bracket = build_bracket_assembly(config)
    left, right = config.restraint_arm_centers
    return build_housing(config), panel, bracket, Pos(left, 0, 0) * foot, Pos(right, 0, 0) * foot, coupling
