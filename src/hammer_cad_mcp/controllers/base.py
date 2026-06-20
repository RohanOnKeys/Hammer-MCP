from __future__ import annotations

from abc import ABC, abstractmethod

from hammer_cad_mcp.schemas import Point, Position3, ScriptResult, Vec3


class Dxf2DController(ABC):
    @abstractmethod
    def connect(self) -> None: ...

    @abstractmethod
    def draw_line(self, start: Point, end: Point, layer: str | None = None, color: str | None = None) -> str: ...

    @abstractmethod
    def save_drawing(self, filename: str | None = None) -> str: ...

    @abstractmethod
    def execute_script(self, code: str, dry_run: bool = False) -> ScriptResult: ...


class OpenScad3DController(ABC):
    @abstractmethod
    def create_box(self, size: Vec3, position: Position3) -> str: ...

    @abstractmethod
    def export_model(self, fmt: str, output_path: str) -> str: ...

    @abstractmethod
    def execute_script(self, code: str, dry_run: bool = False) -> ScriptResult: ...

