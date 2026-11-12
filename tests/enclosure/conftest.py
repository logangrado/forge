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
    if "mounts" in changes:
        if "components" in changes:
            raise ValueError("cannot supply both mounts and components")
        mounts = changes.pop("mounts")
        changes["components"] = [dict(x=0, y=0, width=1, depth=1, alignment="LOWER_LEFT", mounts=mounts)]
    return EnclosureConfig(**(values | changes))
