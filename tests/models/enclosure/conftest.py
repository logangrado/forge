from forge.models.enclosure.schema import EnclosureConfig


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
        changes["components"] = [
            dict(
                x=2,
                y=2,
                width=1,
                depth=1,
                alignment="LOWER_LEFT",
                mounts=[m | {"x": m["x"] - 2, "y": m["y"] - 2} for m in mounts],
            )
        ]
    values.update(changes)
    floor = {"thickness": values.pop("floor_thickness"), "min_material_below_pilot": values.pop("min_floor_thickness")}
    edges = {"style": values.pop("edge_style", "ROUNDED"), "size": values.pop("edge_size", 0)}
    fastener = {
        key: values.pop("lid_" + key)
        for key in ("screw_diameter", "pilot_allowance", "pilot_depth", "clearance_allowance", "boss_diameter")
    }
    lid = {"thickness": values.pop("lid_thickness"), "fastener": fastener}
    if "registration" in values:
        lid["registration"] = values.pop("registration")
    width, depth = values.pop("width"), values.pop("depth")
    wall = values["wall_thickness"]
    components = values.pop("components", [])
    components = [c | {"x": c["x"] - wall, "y": c["y"] - wall} for c in components]
    components.append(dict(x=0, y=0, width=width - 2 * wall, depth=depth - 2 * wall, alignment="LOWER_LEFT"))
    return EnclosureConfig(**values, padding=0, components=components, floor=floor, edges=edges, lid=lid)
