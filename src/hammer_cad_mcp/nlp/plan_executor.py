from __future__ import annotations

from typing import Any

from hammer_cad_mcp.registry import ControllerRegistry
from hammer_cad_mcp.schemas import CadPlan, Point, Position3, Vec3


def _point(value: list[float]) -> Point:
    if len(value) not in {2, 3}:
        raise ValueError("point must contain two or three coordinates")
    return Point(x=value[0], y=value[1], z=value[2] if len(value) == 3 else 0)


def _position(value: list[float] | None) -> Position3:
    value = value or [0, 0, 0]
    if len(value) != 3:
        raise ValueError("3D position must contain three coordinates")
    return Position3(x=value[0], y=value[1], z=value[2])


def normalize_plan_geometry(plan: CadPlan, request: str) -> CadPlan:
    """Apply deterministic CAD corrections to model-produced plans."""
    lowered = request.lower()
    wants_holes = "hole" in lowered
    wants_blind = "blind" in lowered or "depth" in lowered
    if not wants_holes or wants_blind:
        return plan
    operations = {operation.id: operation for operation in plan.operations}
    for operation in plan.operations:
        if operation.tool != "boolean_difference":
            continue
        references = operation.args.get("object_ids", [])
        if len(references) < 2:
            continue
        base = operations.get(references[0])
        if not base or base.tool != "create_box":
            continue
        base_position = base.args.get("position", [0, 0, 0])
        base_size = base.args.get("size")
        if not base_size or len(base_size) != 3:
            continue
        bottom = float(base_position[2]) - 1.0
        through_height = float(base_size[2]) + 2.0
        for reference in references[1:]:
            cutter = operations.get(reference)
            if not cutter or cutter.tool != "create_cylinder":
                continue
            position = list(cutter.args.get("position", [0, 0, 0]))
            while len(position) < 3:
                position.append(0)
            position[2] = bottom
            cutter.args["position"] = position
            cutter.args["height"] = through_height
    return plan


class PlanExecutor:
    def __init__(
        self,
        registry: ControllerRegistry,
        object_aliases: dict[str, str] | None = None,
    ):
        self.registry = registry
        self.object_aliases = object_aliases if object_aliases is not None else {}

    def execute(self, plan: CadPlan) -> list[tuple[str, str]]:
        self.validate(plan)
        results: list[tuple[str, str]] = []
        for operation in plan.operations:
            result = self._execute_operation(operation.tool, operation.args)
            if operation.tool.startswith(("create_", "linear_", "boolean_")) and operation.tool != "create_layer":
                self.object_aliases[operation.id] = result
            results.append((operation.id, result))
        return results

    def validate(self, plan: CadPlan) -> None:
        """Validate references before changing controller state."""
        seen = set(self.object_aliases)
        for operation in plan.operations:
            if operation.id in seen:
                raise ValueError(f"duplicate operation id {operation.id!r}")
            if operation.tool.startswith("boolean_"):
                references = operation.args.get("object_ids")
                if not isinstance(references, list) or len(references) < 2:
                    raise ValueError("boolean operations need at least two object ids")
                missing = [value for value in references if value not in seen]
                if missing:
                    raise ValueError(f"unknown object aliases: {', '.join(missing)}")
            seen.add(operation.id)

    def _references(self, values: list[str]) -> list[str]:
        if len(values) < 2:
            raise ValueError("boolean operations need at least two object ids")
        missing = [value for value in values if value not in self.object_aliases]
        if missing:
            raise ValueError(f"unknown object aliases: {', '.join(missing)}")
        return [self.object_aliases[value] for value in values]

    def _execute_operation(self, tool: str, args: dict[str, Any]) -> str:
        dxf = self.registry.get("dxf")
        scad = self.registry.get("openscad")
        if tool == "create_box":
            size = args["size"]
            return scad.create_box(Vec3(x=size[0], y=size[1], z=size[2]), _position(args.get("position")))
        if tool == "create_cylinder":
            return scad.create_cylinder(args["radius"], args["height"], _position(args.get("position")))
        if tool == "create_sphere":
            return scad.create_sphere(args["radius"], _position(args.get("position")))
        if tool == "linear_extrude":
            return scad.linear_extrude([_point(value) for value in args["profile_points"]], args["height"])
        if tool == "boolean_union":
            return scad.boolean_union(self._references(args["object_ids"]))
        if tool == "boolean_difference":
            return scad.boolean_difference(self._references(args["object_ids"]))
        if tool == "boolean_intersection":
            return scad.boolean_intersection(self._references(args["object_ids"]))
        if tool == "openscad_script":
            result = scad.execute_script(args["code"])
            if not result.success:
                raise ValueError(result.message)
            return "openscad_script"
        common = {"layer": args.get("layer"), "color": args.get("color")}
        if tool == "draw_line":
            return dxf.draw_line(_point(args["start"]), _point(args["end"]), **common)
        if tool == "draw_circle":
            return dxf.draw_circle(_point(args["center"]), args["radius"], **common)
        if tool == "draw_arc":
            return dxf.draw_arc(
                _point(args["center"]), args["radius"],
                args["start_angle"], args["end_angle"], **common,
            )
        if tool == "draw_polyline":
            return dxf.draw_polyline(
                [_point(value) for value in args["points"]],
                args.get("closed", False), **common,
            )
        if tool == "draw_rectangle":
            return dxf.draw_rectangle(_point(args["corner1"]), _point(args["corner2"]), **common)
        if tool == "draw_text":
            return dxf.draw_text(
                _point(args["position"]), args["content"],
                args.get("height", 2.5), **common,
            )
        if tool == "draw_hatch":
            return dxf.draw_hatch(
                [_point(value) for value in args["boundary"]],
                args.get("pattern", "SOLID"), args.get("scale", 1.0), **common,
            )
        if tool == "add_dimension":
            return dxf.add_dimension(
                _point(args["point1"]), _point(args["point2"]), _point(args["dim_line_point"])
            )
        if tool == "create_layer":
            return dxf.create_layer(args["name"], args.get("color"))
        raise ValueError(f"unsupported planned tool {tool!r}")
