from __future__ import annotations

from functools import lru_cache
from typing import Literal

from mcp.server.fastmcp import FastMCP

from hammer_cad_mcp.config import load_config
from hammer_cad_mcp.nlp import (
    CommandProcessor,
    IntentRouter,
    OllamaPlanner,
    OllamaPlannerError,
    PlanExecutor,
    normalize_plan_geometry,
)
from hammer_cad_mcp.registry import ControllerRegistry
from hammer_cad_mcp.schemas import (
    CommandTrace,
    PlanExecutionResult,
    Point,
    Position3,
    ScriptResult,
    ToolResult,
    Vec3,
)

config = load_config()
mcp = FastMCP(config.server.name, json_response=True)
_process_aliases: dict[str, str] = {}


@lru_cache(maxsize=1)
def registry() -> ControllerRegistry:
    return ControllerRegistry(config)


def _entity(entity_id: str, message: str) -> ToolResult:
    return ToolResult(entity_id=entity_id, message=message)


@mcp.tool()
def draw_line(start: Point, end: Point, layer: str | None = None, color: str | None = None) -> ToolResult:
    """Draw a DXF line."""
    return _entity(registry().get("dxf").draw_line(start, end, layer, color), "line created")


@mcp.tool()
def draw_circle(center: Point, radius: float, layer: str | None = None, color: str | None = None) -> ToolResult:
    """Draw a DXF circle."""
    return _entity(registry().get("dxf").draw_circle(center, radius, layer, color), "circle created")


@mcp.tool()
def draw_arc(
    center: Point, radius: float, start_angle: float, end_angle: float,
    layer: str | None = None, color: str | None = None,
) -> ToolResult:
    """Draw a DXF arc using angles in degrees."""
    return _entity(
        registry().get("dxf").draw_arc(center, radius, start_angle, end_angle, layer, color),
        "arc created",
    )


@mcp.tool()
def draw_polyline(
    points: list[Point], closed: bool = False,
    layer: str | None = None, color: str | None = None,
) -> ToolResult:
    """Draw a DXF lightweight polyline."""
    return _entity(registry().get("dxf").draw_polyline(points, closed, layer, color), "polyline created")


@mcp.tool()
def draw_rectangle(
    corner1: Point, corner2: Point,
    layer: str | None = None, color: str | None = None,
) -> ToolResult:
    """Draw an axis-aligned DXF rectangle."""
    return _entity(registry().get("dxf").draw_rectangle(corner1, corner2, layer, color), "rectangle created")


@mcp.tool()
def draw_text(
    position: Point, content: str, height: float = 2.5,
    layer: str | None = None, color: str | None = None,
) -> ToolResult:
    """Add single-line text to the DXF drawing."""
    return _entity(registry().get("dxf").draw_text(position, content, height, layer, color), "text created")


@mcp.tool()
def draw_hatch(
    boundary: list[Point], pattern: str = "SOLID", scale: float = 1.0,
    layer: str | None = None, color: str | None = None,
) -> ToolResult:
    """Add a hatch inside a closed polygon boundary."""
    return _entity(
        registry().get("dxf").draw_hatch(boundary, pattern, scale, layer, color),
        "hatch created",
    )


@mcp.tool()
def add_dimension(point1: Point, point2: Point, dim_line_point: Point) -> ToolResult:
    """Add a linear DXF dimension."""
    return _entity(registry().get("dxf").add_dimension(point1, point2, dim_line_point), "dimension created")


@mcp.tool()
def create_layer(name: str, color: str | None = None) -> ToolResult:
    """Create or update a DXF layer."""
    return _entity(registry().get("dxf").create_layer(name, color), "layer ready")


@mcp.tool()
def save_drawing(filename: str | None = None) -> ToolResult:
    """Save the current drawing as DXF."""
    path = registry().get("dxf").save_drawing(filename)
    return ToolResult(path=path, message="drawing saved")


@mcp.tool()
def render_preview_2d(output_path: str = "preview-2d.png") -> ToolResult:
    """Render the current DXF drawing to PNG."""
    path = registry().get("dxf").render_preview(output_path)
    return ToolResult(path=path, message="2D preview rendered")


@mcp.tool()
def create_box(size: Vec3, position: Position3 = Position3()) -> ToolResult:
    """Create an OpenSCAD box."""
    return _entity(registry().get("openscad").create_box(size, position), "box created")


@mcp.tool()
def create_cylinder(radius: float, height: float, position: Position3 = Position3()) -> ToolResult:
    """Create an OpenSCAD cylinder."""
    return _entity(registry().get("openscad").create_cylinder(radius, height, position), "cylinder created")


@mcp.tool()
def create_sphere(radius: float, position: Position3 = Position3()) -> ToolResult:
    """Create an OpenSCAD sphere."""
    return _entity(registry().get("openscad").create_sphere(radius, position), "sphere created")


@mcp.tool()
def linear_extrude(profile_points: list[Point], height: float) -> ToolResult:
    """Extrude a closed 2D polygon in OpenSCAD."""
    return _entity(registry().get("openscad").linear_extrude(profile_points, height), "profile extruded")


@mcp.tool()
def boolean_union(object_ids: list[str]) -> ToolResult:
    """Union OpenSCAD objects."""
    return _entity(registry().get("openscad").boolean_union(object_ids), "union created")


@mcp.tool()
def boolean_difference(object_ids: list[str]) -> ToolResult:
    """Subtract later OpenSCAD objects from the first."""
    return _entity(registry().get("openscad").boolean_difference(object_ids), "difference created")


@mcp.tool()
def boolean_intersection(object_ids: list[str]) -> ToolResult:
    """Intersect OpenSCAD objects."""
    return _entity(registry().get("openscad").boolean_intersection(object_ids), "intersection created")


@mcp.tool()
def save_openscad(output_path: str = "model.scad") -> ToolResult:
    """Save the current OpenSCAD source without invoking the CLI."""
    path = registry().get("openscad").save_script(output_path)
    return ToolResult(path=path, message="OpenSCAD source saved")


@mcp.tool()
def render_preview_3d(output_path: str = "preview-3d.png") -> ToolResult:
    """Render the current OpenSCAD model to PNG."""
    path = registry().get("openscad").render_preview(output_path)
    return ToolResult(path=path, message="3D preview rendered")


@mcp.tool()
def export_model(format: Literal["stl", "3mf", "off"], output_path: str) -> ToolResult:
    """Export the current OpenSCAD model."""
    path = registry().get("openscad").export_model(format, output_path)
    return ToolResult(path=path, message=f"{format.upper()} model exported")


@mcp.tool()
def execute_script(
    tier: Literal["dxf", "openscad"], code: str, dry_run: bool = False,
) -> ScriptResult:
    """Execute guarded ezdxf Python or append raw OpenSCAD code."""
    return registry().get(tier).execute_script(code, dry_run)


@mcp.tool()
def process_command(text: str, context: dict | None = None) -> PlanExecutionResult | CommandTrace:
    """Plan and execute a natural-language CAD request."""
    del context
    if config.nlp.engine == "ollama":
        planner = OllamaPlanner(
            model=config.nlp.ollama_model,
            base_url=config.nlp.ollama_url,
            timeout_seconds=config.nlp.timeout_seconds,
        )
        try:
            plan = normalize_plan_geometry(
                planner.plan(text, sorted(_process_aliases)),
                text,
            )
            results = dict(PlanExecutor(registry(), _process_aliases).execute(plan))
            return PlanExecutionResult(
                engine="ollama",
                model=config.nlp.ollama_model,
                plan=plan,
                results=results,
            )
        except OllamaPlannerError:
            if not config.nlp.fallback_llm:
                raise
    command = CommandProcessor().parse(text)
    return IntentRouter(registry()).execute(command)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
