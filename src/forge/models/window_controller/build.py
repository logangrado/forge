from build123d import Location, Pos, Rot

from forge.model import AssemblyInstance, Model, PrintablePart
from forge.models.window_controller.bracket import BRACKET_PRINT_LOCATION, build_bracket
from forge.models.window_controller.config import Config
from forge.models.window_controller.coupling import build_coupling
from forge.models.window_controller.foot import FOOT_PRINT_LOCATION, build_foot
from forge.models.window_controller.housing import build_housing
from forge.models.window_controller.panel import build_panel


def build(config: Config = Config()) -> Model:
    """Build printable parts and their housing-relative assembly placements."""
    p = config.panel
    transform = Pos(0, 0, config.housing.height) * Rot(-config.housing.angle, 0, 0)
    socket_start = p.shelf_position + p.shelf_thickness / 2
    left, right = config.restraint_arm_centers
    return Model(
        (
            PrintablePart("housing", build_housing(config), (AssemblyInstance("housing", Location()),)),
            PrintablePart("panel", build_panel(config), (AssemblyInstance("panel", transform),)),
            PrintablePart(
                "bracket", build_bracket(config), (AssemblyInstance("bracket", BRACKET_PRINT_LOCATION.inverse()),)
            ),
            PrintablePart(
                "foot",
                build_foot(config),
                (
                    AssemblyInstance("left_foot", Pos(left, 0, 0) * FOOT_PRINT_LOCATION.inverse()),
                    AssemblyInstance("right_foot", Pos(right, 0, 0) * FOOT_PRINT_LOCATION.inverse()),
                ),
            ),
            PrintablePart(
                "coupling",
                build_coupling(config),
                (
                    AssemblyInstance(
                        "coupling", transform * Pos(p.shaft_x, socket_start, p.shaft_height) * Rot(-90, 0, 0)
                    ),
                ),
            ),
        )
    )
