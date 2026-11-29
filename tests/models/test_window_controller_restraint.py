import math
import shutil

import pytest
from solid2 import cube, cylinder, union

from forge.models import window_controller_body, window_controller_panel
from forge.models import window_controller_restraint as restraint
from forge.render import render

pytestmark = pytest.mark.skipif(shutil.which("openscad") is None, reason="OpenSCAD required")


def empty(model, tmp_path):
    with pytest.raises(RuntimeError, match="Current top level object is empty"):
        render(model, "intersection", out_dir=tmp_path, show=False)


def test_body_ears_flush_at_rear_and_extend_toward_window(tmp_path):
    body = window_controller_body.build()
    for x in (-66, 64):
        render(cube([1, 1, 1]).translate(x, 49, 2) * body, "ear", out_dir=tmp_path, show=False)
        render(cube([1, 1, 1]).translate(x, 74.9, 2) * body, "ear tip", out_dir=tmp_path, show=False)
        empty(cube([1, 1, 1]).translate(x, 76.1, 2) * body, tmp_path)
        empty(cube([1, 1, 1]).translate(x, -1.1, 2) * body, tmp_path)
        empty(cube([1, 1, 1]).translate(x, 60, 4.1) * body, tmp_path)
    for x in (-67.9, 66.9):
        render(cube([1, 1, 1]).translate(x, 30, 2) * body, "ear edge", out_dir=tmp_path, show=False)
    empty(cube([1, 1, 1]).translate(68.1, 60, 2) * body, tmp_path)
    empty(cube([1, 1, 1]).translate(-69.1, 60, 2) * body, tmp_path)
    render(cube([9, 25, 3.9]).translate(59, 25, 0.05) * body, "bond", out_dir=tmp_path, show=False)
    render(cube([9, 25, 3.9]).translate(-68, 25, 0.05) * body, "bond", out_dir=tmp_path, show=False)


def test_two_clamp_arms_and_adjustable_feet(tmp_path):
    bracket = restraint.clamp_bracket()
    for x in (-45, 45):
        render(bracket * cube([1, 1, 1]).translate(x, -35, -40), "arm", out_dir=tmp_path, show=False)
        for offset in (-5, 0, 5):
            jaw = restraint.clamp_jaw().translate(x, -0.1, offset)
            empty(bracket * jaw, tmp_path)
            for z in (-70, -80):
                empty(jaw * cylinder(d=2, h=8).rotate(90, 0, 0).translate(x, -35, z), tmp_path)
    empty(bracket * cube([10, 10, 20]).translate(-5, -37, -50), tmp_path)


def test_arm_pilots_pass_through_both_faces(tmp_path):
    bracket = restraint.clamp_bracket()
    for x in (-45, 45):
        for z in (-70, -80):
            empty(bracket * cube([0.2, 5.8, 0.2]).translate(x - 0.1, -36.9, z - 0.1), tmp_path)


def test_rear_bolt_washers_and_tools_clear_and_have_seats(tmp_path):
    body = window_controller_body.build()
    bracket = restraint.clamp_bracket()
    height = 15 + 50 * math.tan(math.radians(47))
    panel = window_controller_panel.build().rotate(-47, 0, 0).translate(0, 0, height)
    jaws = union()(*[restraint.clamp_jaw().translate(x, -0.1, 0) for x in (-45, 45)])
    assembly = union()(body, bracket, panel, jaws)
    for x in (-45, 45):
        washer_and_driver = cylinder(d=9, h=40).rotate(90, 0, 0).translate(x, -6.01, 12)
        nut_and_tool = cylinder(d=8, h=20).rotate(-90, 0, 0).translate(x, 3.01, 12)
        empty(assembly * washer_and_driver, tmp_path)
        empty(assembly * nut_and_tool, tmp_path)
        for y, part in ((-6, bracket), (2.9, body)):
            seat = (cylinder(d=9, h=0.1) - cylinder(d=3.6, h=0.1)).rotate(-90, 0, 0).translate(x, y, 12)
            empty(seat - part, tmp_path)


def test_assembly_clearance_and_panel_access(tmp_path):
    body = window_controller_body.build()
    bracket = restraint.clamp_bracket().translate(0, -0.1, 0)
    jaws = union()(*[restraint.clamp_jaw().translate(x, -0.2, 0) for x in (-45, 45)])
    empty(body * bracket, tmp_path)
    empty(body * jaws, tmp_path)
    for x in (-45, 45):
        bolt = cylinder(d=3, h=12).rotate(-90, 0, 0).translate(x, -6.2, 12)
        empty(union()(body, bracket) * bolt, tmp_path)
        pad = cube([20, 14, 3.999]).translate(x - 10, -34, -92.349)
        empty(pad * union()(body, bracket, jaws), tmp_path)
    height = 15 + 50 * math.tan(math.radians(47))
    panel = window_controller_panel.build().rotate(-47, 0, 0).translate(0, 0, height)
    empty(panel * union()(bracket, jaws), tmp_path)
    tools = union()(
        *[
            cylinder(d=5, h=30).translate(x, t, 3.2).rotate(-47, 0, 0).translate(0, 0, height)
            for x in (-63, 63)
            for t in (15, 50 / math.cos(math.radians(47)) - 15)
        ]
    )
    empty(union()(body, bracket, jaws) * tools, tmp_path)
    jaw_tools = union()(
        *[cylinder(d=6, h=25).rotate(90, 0, 0).translate(x, -43.3, z) for x in (-45, 45) for z in (-70, -80)]
    )
    empty(union()(bracket, jaws) * jaw_tools, tmp_path)
    empty(union()(body, bracket, jaws) * cube([200, 20, 150]).translate(-100, 76, 20), tmp_path)
