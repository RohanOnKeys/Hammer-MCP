from __future__ import annotations

import logging
import uuid
from pathlib import Path

import ezdxf
from ezdxf import colors

from hammer_cad_mcp.controllers.base import Dxf2DController
from hammer_cad_mcp.schemas import Point, ScriptResult
from hammer_cad_mcp.scripting.executor import ScriptExecutor

logger = logging.getLogger(__name__)

COLOR_NAMES = {
    "red": colors.RED,
    "yellow": colors.YELLOW,
    "green": colors.GREEN,
    "cyan": colors.CYAN,
    "blue": colors.BLUE,
    "magenta": colors.MAGENTA,
    "white": colors.WHITE,
    "black": 7,
}


class EzdxfController(Dxf2DController):
    def __init__(
        self,
        output_directory: Path,
        dxf_version: str = "R2018",
        allow_filesystem_in_exec: bool = False,
    ):
        self.output_directory = output_directory
        self.output_directory.mkdir(parents=True, exist_ok=True)
        self.dxf_version = dxf_version
        self.executor = ScriptExecutor(
            self.output_directory / "script-audit.jsonl",
            allow_filesystem=allow_filesystem_in_exec,
        )
        self.doc = None
        self.msp = None
        self.connect()

    def connect(self) -> None:
        self.doc = ezdxf.new(self.dxf_version, setup=True)
        self.msp = self.doc.modelspace()

    def _id(self, entity: object) -> str:
        handle = getattr(getattr(entity, "dxf", None), "handle", None)
        return str(handle or uuid.uuid4().hex)

    def _attributes(self, layer: str | None, color: str | None) -> dict[str, object]:
        attrs: dict[str, object] = {}
        if layer:
            self.create_layer(layer, None)
            attrs["layer"] = layer
        if color:
            key = color.lower()
            if key not in COLOR_NAMES:
                raise ValueError(f"unsupported color {color!r}")
            attrs["color"] = COLOR_NAMES[key]
        return attrs

    def draw_line(self, start: Point, end: Point, layer: str | None = None, color: str | None = None) -> str:
        return self._id(self.msp.add_line(start.xyz(), end.xyz(), dxfattribs=self._attributes(layer, color)))

    def draw_circle(self, center: Point, radius: float, layer: str | None = None, color: str | None = None) -> str:
        if radius <= 0:
            raise ValueError("radius must be positive")
        return self._id(self.msp.add_circle(center.xyz(), radius, dxfattribs=self._attributes(layer, color)))

    def draw_arc(
        self, center: Point, radius: float, start_angle: float, end_angle: float,
        layer: str | None = None, color: str | None = None,
    ) -> str:
        if radius <= 0:
            raise ValueError("radius must be positive")
        return self._id(self.msp.add_arc(
            center.xyz(), radius, start_angle, end_angle,
            dxfattribs=self._attributes(layer, color),
        ))

    def draw_polyline(
        self, points: list[Point], closed: bool = False,
        layer: str | None = None, color: str | None = None,
    ) -> str:
        if len(points) < 2:
            raise ValueError("at least two points are required")
        return self._id(self.msp.add_lwpolyline(
            [point.xy() for point in points],
            close=closed,
            dxfattribs=self._attributes(layer, color),
        ))

    def draw_rectangle(
        self, corner1: Point, corner2: Point,
        layer: str | None = None, color: str | None = None,
    ) -> str:
        points = [
            Point(x=corner1.x, y=corner1.y, z=corner1.z),
            Point(x=corner2.x, y=corner1.y, z=corner1.z),
            Point(x=corner2.x, y=corner2.y, z=corner1.z),
            Point(x=corner1.x, y=corner2.y, z=corner1.z),
        ]
        return self.draw_polyline(points, closed=True, layer=layer, color=color)

    def draw_text(
        self, position: Point, content: str, height: float = 2.5,
        layer: str | None = None, color: str | None = None,
    ) -> str:
        if height <= 0:
            raise ValueError("height must be positive")
        entity = self.msp.add_text(content, height=height, dxfattribs=self._attributes(layer, color))
        entity.set_placement(position.xyz())
        return self._id(entity)

    def draw_hatch(
        self, boundary: list[Point], pattern: str = "SOLID", scale: float = 1.0,
        layer: str | None = None, color: str | None = None,
    ) -> str:
        if len(boundary) < 3:
            raise ValueError("at least three boundary points are required")
        hatch = self.msp.add_hatch(dxfattribs=self._attributes(layer, color))
        if pattern.upper() != "SOLID":
            hatch.set_pattern_fill(pattern, scale=scale)
        hatch.paths.add_polyline_path([point.xy() for point in boundary], is_closed=True)
        return self._id(hatch)

    def add_dimension(self, point1: Point, point2: Point, dim_line_point: Point) -> str:
        dimension = self.msp.add_linear_dim(
            base=dim_line_point.xy(),
            p1=point1.xy(),
            p2=point2.xy(),
        )
        dimension.render()
        return self._id(dimension.dimension)

    def create_layer(self, name: str, color: str | None = None) -> str:
        if name in self.doc.layers:
            layer = self.doc.layers.get(name)
        else:
            layer = self.doc.layers.add(name)
        if color:
            key = color.lower()
            if key not in COLOR_NAMES:
                raise ValueError(f"unsupported color {color!r}")
            layer.color = COLOR_NAMES[key]
        return name

    def _output_path(self, value: str | None, suffix: str) -> Path:
        path = Path(value) if value else Path(f"hammer-{uuid.uuid4().hex[:8]}{suffix}")
        if not path.suffix:
            path = path.with_suffix(suffix)
        if not path.is_absolute():
            path = self.output_directory / path
        path.parent.mkdir(parents=True, exist_ok=True)
        return path.resolve()

    def save_drawing(self, filename: str | None = None) -> str:
        path = self._output_path(filename, ".dxf")
        self.doc.saveas(path)
        return str(path)

    def render_preview(self, output_path: str) -> str:
        from ezdxf.addons.drawing import Frontend, RenderContext
        from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
        import matplotlib.pyplot as plt

        path = self._output_path(output_path, ".png")
        figure = plt.figure()
        axis = figure.add_axes([0, 0, 1, 1])
        Frontend(RenderContext(self.doc), MatplotlibBackend(axis)).draw_layout(self.msp, finalize=True)
        figure.savefig(path, dpi=150)
        plt.close(figure)
        return str(path)

    def execute_script(self, code: str, dry_run: bool = False) -> ScriptResult:
        return self.executor.execute_dxf(
            code,
            {"doc": self.doc, "msp": self.msp, "ezdxf": ezdxf},
            dry_run=dry_run,
        )

