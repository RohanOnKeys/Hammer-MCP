from __future__ import annotations

import re

from hammer_cad_mcp.nlp.keywords import COLORS, DXF_SHAPES, OPENSCAD_SHAPES
from hammer_cad_mcp.schemas import Command


class CommandProcessor:
    number_pattern = re.compile(r"-?\d+(?:\.\d+)?")
    point_pattern = re.compile(
        r"\(?\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)"
        r"(?:\s*,\s*(-?\d+(?:\.\d+)?))?\s*\)?"
    )

    def parse(self, text: str) -> Command:
        lowered = text.lower()
        domain, shape = self._shape(lowered)
        color = next((item for item in COLORS if re.search(rf"\b{item}\b", lowered)), None)
        layer_match = re.search(r"\blayer\s+['\"]?([\w.-]+)", text, re.IGNORECASE)
        layer = layer_match.group(1) if layer_match else None
        params = self._params(domain, shape, lowered)
        return Command(
            domain=domain,
            action="create" if domain == "openscad" else "draw",
            shape=shape,
            params=params,
            color=color,
            layer=layer,
            source_text=text,
        )

    @staticmethod
    def _shape(text: str) -> tuple[str, str]:
        for shape, words in DXF_SHAPES.items():
            if any(re.search(rf"\b{re.escape(word)}\b", text) for word in words):
                return "dxf", shape
        for shape, words in OPENSCAD_SHAPES.items():
            if any(re.search(rf"\b{re.escape(word)}\b", text) for word in words):
                return "openscad", shape
        raise ValueError("could not infer a supported CAD shape")

    def _points(self, text: str) -> list[list[float]]:
        points = []
        for match in self.point_pattern.finditer(text):
            points.append([
                float(match.group(1)),
                float(match.group(2)),
                float(match.group(3) or 0),
            ])
        return points

    def _named(self, text: str, name: str) -> float | None:
        match = re.search(rf"\b{name}\s*(?:=|of|is)?\s*(-?\d+(?:\.\d+)?)", text)
        return float(match.group(1)) if match else None

    def _params(self, domain: str, shape: str, text: str) -> dict[str, object]:
        points = self._points(text)
        if domain == "dxf":
            if shape == "line":
                if len(points) < 2:
                    raise ValueError("line commands need two coordinate points")
                return {"start": points[0], "end": points[1]}
            if shape in {"rectangle", "polyline"}:
                if len(points) < 2:
                    raise ValueError(f"{shape} commands need coordinate points")
                return {"points": points}
            if shape == "circle":
                radius = self._named(text, "radius")
                if not points or radius is None:
                    raise ValueError("circle commands need a center point and radius")
                return {"center": points[0], "radius": radius}
            if shape == "arc":
                radius = self._named(text, "radius")
                start = self._named(text, "start")
                end = self._named(text, "end")
                if not points or None in (radius, start, end):
                    raise ValueError("arc commands need center, radius, start, and end angles")
                return {"center": points[0], "radius": radius, "start_angle": start, "end_angle": end}
        if shape == "box":
            dimensions = re.search(
                r"(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)",
                text,
            )
            if not dimensions:
                raise ValueError("box commands need dimensions like 10x20x30")
            return {"size": [float(value) for value in dimensions.groups()], "position": points[0] if points else [0, 0, 0]}
        radius = self._named(text, "radius")
        if shape == "sphere":
            if radius is None:
                raise ValueError("sphere commands need a radius")
            return {"radius": radius, "position": points[0] if points else [0, 0, 0]}
        height = self._named(text, "height")
        if radius is None or height is None:
            raise ValueError("cylinder commands need radius and height")
        return {"radius": radius, "height": height, "position": points[0] if points else [0, 0, 0]}

