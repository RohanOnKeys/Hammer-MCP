from __future__ import annotations

from hammer_cad_mcp.registry import ControllerRegistry
from hammer_cad_mcp.schemas import Command, CommandTrace, Point, Position3, ToolResult, Vec3


def _point(values: list[float]) -> Point:
    return Point(x=values[0], y=values[1], z=values[2] if len(values) > 2 else 0)


def _position(values: list[float]) -> Position3:
    return Position3(x=values[0], y=values[1], z=values[2] if len(values) > 2 else 0)


class IntentRouter:
    def __init__(self, registry: ControllerRegistry):
        self.registry = registry

    def execute(self, command: Command) -> CommandTrace:
        controller = self.registry.get(command.domain)
        params = command.params
        if command.domain == "dxf":
            common = {"layer": command.layer, "color": command.color}
            if command.shape == "line":
                entity_id = controller.draw_line(_point(params["start"]), _point(params["end"]), **common)
            elif command.shape == "circle":
                entity_id = controller.draw_circle(_point(params["center"]), params["radius"], **common)
            elif command.shape == "arc":
                entity_id = controller.draw_arc(
                    _point(params["center"]), params["radius"],
                    params["start_angle"], params["end_angle"], **common,
                )
            elif command.shape == "rectangle":
                entity_id = controller.draw_rectangle(
                    _point(params["points"][0]), _point(params["points"][1]), **common,
                )
            elif command.shape == "polyline":
                entity_id = controller.draw_polyline(
                    [_point(item) for item in params["points"]], **common,
                )
            else:
                raise ValueError(f"unsupported DXF intent {command.shape!r}")
        else:
            position = _position(params["position"])
            if command.shape == "box":
                entity_id = controller.create_box(
                    Vec3(x=params["size"][0], y=params["size"][1], z=params["size"][2]),
                    position,
                )
            elif command.shape == "cylinder":
                entity_id = controller.create_cylinder(params["radius"], params["height"], position)
            elif command.shape == "sphere":
                entity_id = controller.create_sphere(params["radius"], position)
            else:
                raise ValueError(f"unsupported OpenSCAD intent {command.shape!r}")
        return CommandTrace(
            command=command,
            result=ToolResult(entity_id=entity_id, message=f"created {command.shape}"),
        )

