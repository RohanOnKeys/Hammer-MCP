import shutil
from pathlib import Path

import pytest

from hammer_cad_mcp.controllers.openscad_controller import OpenScadController
from hammer_cad_mcp.schemas import Point, Position3, Vec3

OPENSCAD_BINARY = (
    shutil.which("openscad")
    or (
        "C:/Program Files/OpenSCAD/openscad.exe"
        if Path("C:/Program Files/OpenSCAD/openscad.exe").is_file()
        else None
    )
)


def test_generates_primitives_extrusion_and_boolean(tmp_path: Path):
    controller = OpenScadController(tmp_path)
    box = controller.create_box(Vec3(x=10, y=20, z=30), Position3(x=1, y=2, z=3))
    cylinder = controller.create_cylinder(3, 30)
    controller.create_sphere(5)
    controller.linear_extrude(
        [Point(x=0, y=0), Point(x=10, y=0), Point(x=0, y=10)],
        4,
    )
    result = controller.boolean_difference([box, cylinder])
    text = controller.script_text()
    assert f"module {result}()" in text
    assert "difference()" in text
    assert "cube([10, 20, 30]" in text
    assert "cylinder(r=3, h=30" in text
    assert "sphere(r=5" in text
    assert "linear_extrude(height=4)" in text


def test_saves_scad_without_openscad_binary(tmp_path: Path):
    controller = OpenScadController(tmp_path)
    controller.create_box(Vec3(x=1, y=2, z=3))
    path = controller.save_script("model.scad")
    assert Path(path).read_text(encoding="utf-8").endswith("\n")


def test_missing_openscad_error_is_specific(tmp_path: Path):
    controller = OpenScadController(tmp_path, binary_path="definitely-not-openscad")
    controller.create_sphere(2)
    with pytest.raises(RuntimeError, match="OpenSCAD CLI was not found"):
        controller.export_model("stl", "model.stl")


@pytest.mark.skipif(OPENSCAD_BINARY is None, reason="OpenSCAD CLI is not installed")
def test_real_stl_export(tmp_path: Path):
    controller = OpenScadController(tmp_path, binary_path=OPENSCAD_BINARY)
    controller.create_box(Vec3(x=2, y=3, z=4))
    path = controller.export_model("stl", "box.stl")
    assert Path(path).stat().st_size > 0
