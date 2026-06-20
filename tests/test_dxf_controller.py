from pathlib import Path

import ezdxf

from hammer_cad_mcp.controllers.dxf_controller import EzdxfController
from hammer_cad_mcp.schemas import Point


def test_dxf_round_trip(tmp_path: Path):
    controller = EzdxfController(tmp_path)
    controller.draw_line(Point(x=0, y=0), Point(x=10, y=5), layer="walls", color="red")
    controller.draw_circle(Point(x=5, y=5), 2.5)
    controller.draw_arc(Point(x=5, y=5), 4, 0, 90)
    controller.draw_rectangle(Point(x=0, y=0), Point(x=20, y=10))
    controller.draw_text(Point(x=1, y=1), "Hammer", height=3)
    controller.draw_hatch(
        [Point(x=0, y=0), Point(x=4, y=0), Point(x=4, y=4), Point(x=0, y=4)]
    )
    path = controller.save_drawing("round-trip.dxf")

    document = ezdxf.readfile(path)
    modelspace = document.modelspace()
    types = [entity.dxftype() for entity in modelspace]
    assert {"LINE", "CIRCLE", "ARC", "LWPOLYLINE", "TEXT", "HATCH"} <= set(types)
    line = next(entity for entity in modelspace if entity.dxftype() == "LINE")
    assert line.dxf.layer == "walls"
    assert line.dxf.color == 1


def test_dimension_and_preview(tmp_path: Path):
    controller = EzdxfController(tmp_path)
    controller.add_dimension(Point(x=0, y=0), Point(x=10, y=0), Point(x=0, y=3))
    preview = controller.render_preview("dimension.png")
    assert Path(preview).is_file()
    assert Path(preview).stat().st_size > 0

