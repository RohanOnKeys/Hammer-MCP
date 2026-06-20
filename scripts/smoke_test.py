from __future__ import annotations

from pathlib import Path

import ezdxf

from hammer_cad_mcp.config import load_config
from hammer_cad_mcp.nlp import CommandProcessor, IntentRouter
from hammer_cad_mcp.registry import ControllerRegistry
from hammer_cad_mcp.schemas import Point, Position3, Vec3


def main() -> None:
    registry = ControllerRegistry(load_config())
    dxf = registry.get("dxf")
    dxf.draw_rectangle(Point(x=0, y=0), Point(x=100, y=60), layer="outline")
    dxf.draw_circle(Point(x=50, y=30), 12, layer="features", color="blue")
    IntentRouter(registry).execute(
        CommandProcessor().parse("Draw a red line from (10, 10) to (90, 50) on layer center")
    )
    dxf_path = Path(dxf.save_drawing("hammer-smoke.dxf"))
    entity_count = len(ezdxf.readfile(dxf_path).modelspace())

    scad = registry.get("openscad")
    box = scad.create_box(Vec3(x=40, y=30, z=8), Position3())
    hole = scad.create_cylinder(5, 8, Position3(x=20, y=15, z=0))
    scad.boolean_difference([box, hole])
    scad_path = Path(scad.save_script("hammer-smoke.scad"))

    print(f"DXF: {dxf_path} ({entity_count} entities)")
    print(f"SCAD: {scad_path}")


if __name__ == "__main__":
    main()

