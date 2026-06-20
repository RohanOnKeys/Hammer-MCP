from __future__ import annotations

import shutil
import subprocess
import uuid
from pathlib import Path

from hammer_cad_mcp.controllers.base import OpenScad3DController
from hammer_cad_mcp.schemas import Point, Position3, ScriptResult, Vec3
from hammer_cad_mcp.scripting.executor import ScriptExecutor


def _n(value: float) -> str:
    return f"{value:g}"


class OpenScadController(OpenScad3DController):
    def __init__(
        self,
        output_directory: Path,
        binary_path: str = "openscad",
        render_timeout_seconds: int = 30,
    ):
        self.output_directory = output_directory
        self.output_directory.mkdir(parents=True, exist_ok=True)
        self.binary_path = binary_path
        self.render_timeout_seconds = render_timeout_seconds
        self.objects: dict[str, str] = {}
        self.roots: list[str] = []
        self.raw_code: list[str] = []
        self.executor = ScriptExecutor(self.output_directory / "script-audit.jsonl")

    def _new_object(self, body: str, children: list[str] | None = None) -> str:
        object_id = f"obj_{uuid.uuid4().hex[:10]}"
        self.objects[object_id] = body
        if children:
            self.roots = [item for item in self.roots if item not in children]
        self.roots.append(object_id)
        return object_id

    @staticmethod
    def _translate(position: Position3, body: str) -> str:
        x, y, z = position.values()
        return f"translate([{_n(x)}, {_n(y)}, {_n(z)}]) {body}"

    def create_box(self, size: Vec3, position: Position3 = Position3()) -> str:
        x, y, z = size.values()
        return self._new_object(self._translate(
            position, f"cube([{_n(x)}, {_n(y)}, {_n(z)}], center=false);"
        ))

    def create_cylinder(
        self, radius: float, height: float, position: Position3 = Position3(),
    ) -> str:
        if radius <= 0 or height <= 0:
            raise ValueError("radius and height must be positive")
        return self._new_object(self._translate(
            position, f"cylinder(r={_n(radius)}, h={_n(height)}, $fn=96);"
        ))

    def create_sphere(self, radius: float, position: Position3 = Position3()) -> str:
        if radius <= 0:
            raise ValueError("radius must be positive")
        return self._new_object(self._translate(
            position, f"sphere(r={_n(radius)}, $fn=96);"
        ))

    def linear_extrude(self, profile_points: list[Point], height: float) -> str:
        if len(profile_points) < 3 or height <= 0:
            raise ValueError("extrusion needs three points and a positive height")
        points = ", ".join(f"[{_n(p.x)}, {_n(p.y)}]" for p in profile_points)
        return self._new_object(
            f"linear_extrude(height={_n(height)}) polygon(points=[{points}]);"
        )

    def _boolean(self, operation: str, object_ids: list[str]) -> str:
        minimum = 2
        if len(object_ids) < minimum:
            raise ValueError(f"{operation} requires at least {minimum} objects")
        missing = [item for item in object_ids if item not in self.objects]
        if missing:
            raise KeyError(f"unknown object ids: {', '.join(missing)}")
        calls = " ".join(f"{item}();" for item in object_ids)
        return self._new_object(f"{operation}() {{ {calls} }}", children=object_ids)

    def boolean_union(self, object_ids: list[str]) -> str:
        return self._boolean("union", object_ids)

    def boolean_difference(self, object_ids: list[str]) -> str:
        return self._boolean("difference", object_ids)

    def boolean_intersection(self, object_ids: list[str]) -> str:
        return self._boolean("intersection", object_ids)

    def script_text(self) -> str:
        modules = "\n\n".join(
            f"module {object_id}() {{\n  {body}\n}}"
            for object_id, body in self.objects.items()
        )
        roots = "\n".join(f"{object_id}();" for object_id in self.roots)
        raw = "\n".join(self.raw_code)
        return "\n\n".join(part for part in (modules, roots, raw) if part) + "\n"

    def save_script(self, output_path: str | None = None) -> str:
        path = Path(output_path or f"hammer-{uuid.uuid4().hex[:8]}.scad")
        if not path.suffix:
            path = path.with_suffix(".scad")
        if not path.is_absolute():
            path = self.output_directory / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.script_text(), encoding="utf-8")
        return str(path.resolve())

    def _resolved_binary(self) -> str:
        if Path(self.binary_path).is_file():
            return str(Path(self.binary_path).resolve())
        found = shutil.which(self.binary_path)
        if not found and self.binary_path.lower() in {"openscad", "openscad.exe"}:
            for candidate in (
                Path("C:/Program Files/OpenSCAD/openscad.exe"),
                Path("C:/Program Files (x86)/OpenSCAD/openscad.exe"),
            ):
                if candidate.is_file():
                    found = str(candidate)
                    break
        if not found:
            raise RuntimeError(
                "OpenSCAD CLI was not found. Install OpenSCAD and ensure "
                f"{self.binary_path!r} is on PATH, or set backends.openscad.binary_path."
            )
        return found

    def _render(self, output_path: str, preview: bool) -> str:
        output = Path(output_path)
        if not output.is_absolute():
            output = self.output_directory / output
        output.parent.mkdir(parents=True, exist_ok=True)
        source = output.with_suffix(".scad")
        source.write_text(self.script_text(), encoding="utf-8")
        command = [self._resolved_binary()]
        if preview:
            command.append("--render")
        command.extend(["-o", str(output.resolve()), str(source.resolve())])
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=self.render_timeout_seconds,
            check=False,
        )
        if completed.returncode != 0:
            raise RuntimeError(completed.stderr.strip() or completed.stdout.strip())
        return str(output.resolve())

    def render_preview(self, output_path: str = "preview.png") -> str:
        return self._render(output_path, preview=True)

    def export_model(self, fmt: str, output_path: str) -> str:
        normalized = fmt.lower().lstrip(".")
        if normalized not in {"stl", "3mf", "off"}:
            raise ValueError("format must be stl, 3mf, or off")
        path = Path(output_path)
        if path.suffix.lower() != f".{normalized}":
            path = path.with_suffix(f".{normalized}")
        return self._render(str(path), preview=False)

    def _append_raw(self, code: str) -> None:
        self.raw_code.append(code)

    def execute_script(self, code: str, dry_run: bool = False) -> ScriptResult:
        return self.executor.execute_openscad(code, self._append_raw, dry_run=dry_run)
