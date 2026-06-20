from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class Point(BaseModel):
    x: float
    y: float
    z: float = 0.0

    def xyz(self) -> tuple[float, float, float]:
        return self.x, self.y, self.z

    def xy(self) -> tuple[float, float]:
        return self.x, self.y


class Vec3(BaseModel):
    x: float = Field(gt=0)
    y: float = Field(gt=0)
    z: float = Field(gt=0)

    def values(self) -> tuple[float, float, float]:
        return self.x, self.y, self.z


class Position3(BaseModel):
    x: float = 0
    y: float = 0
    z: float = 0

    def values(self) -> tuple[float, float, float]:
        return self.x, self.y, self.z


class ScriptResult(BaseModel):
    tier: Literal["dxf", "openscad"]
    dry_run: bool
    success: bool
    message: str
    code: str


class ToolResult(BaseModel):
    success: bool = True
    entity_id: str | None = None
    path: str | None = None
    message: str


class Command(BaseModel):
    domain: Literal["dxf", "openscad"]
    action: str
    shape: str
    params: dict[str, Any] = Field(default_factory=dict)
    color: str | None = None
    layer: str | None = None
    source_text: str = ""


class CommandTrace(BaseModel):
    command: Command
    result: ToolResult


class PlanOperation(BaseModel):
    id: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_-]*$")
    tool: Literal[
        "create_box",
        "create_cylinder",
        "create_sphere",
        "linear_extrude",
        "boolean_union",
        "boolean_difference",
        "boolean_intersection",
        "draw_line",
        "draw_circle",
        "draw_arc",
        "draw_polyline",
        "draw_rectangle",
        "draw_text",
        "draw_hatch",
        "add_dimension",
        "create_layer",
        "openscad_script",
    ]
    args: dict[str, Any] = Field(default_factory=dict)


class CadPlan(BaseModel):
    summary: str
    operations: list[PlanOperation] = Field(min_length=1, max_length=40)


class PlanExecutionResult(BaseModel):
    engine: str
    model: str | None = None
    plan: CadPlan
    results: dict[str, str]


class PolylineInput(BaseModel):
    points: list[Point]
    closed: bool = False

    @field_validator("points")
    @classmethod
    def enough_points(cls, value: list[Point]) -> list[Point]:
        if len(value) < 2:
            raise ValueError("at least two points are required")
        return value
