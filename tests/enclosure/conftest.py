from forge.enclosure import EnclosureConfig


def config(**changes):
    values = dict(
        width=100,
        depth=80,
        height=30,
        wall_thickness=2,
        floor_thickness=2,
        lid_thickness=2,
        lid_screw_diameter=3,
        lid_pilot_allowance=0.5,
        lid_clearance_allowance=0.3,
        lid_boss_diameter=8,
        lid_pilot_depth=8,
        min_floor_thickness=1,
    )
    return EnclosureConfig(**(values | changes))
