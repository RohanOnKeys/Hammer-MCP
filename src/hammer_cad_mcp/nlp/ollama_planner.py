from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from hammer_cad_mcp.schemas import CadPlan

SYSTEM_PROMPT = """You are Hammer's CAD planner. Convert the user's request into
a small ordered plan using only the allowed tools in the supplied JSON schema.
Return JSON only.

Coordinates and dimensions are millimeters. Use [x,y,z] arrays for 3D positions
and [x,y,z] point arrays for 2D geometry. If position is omitted, use [0,0,0].

Tool argument contracts:
- create_box: {"size":[x,y,z], "position":[x,y,z]}
- create_cylinder: {"radius":n, "height":n, "position":[x,y,z]}
- create_sphere: {"radius":n, "position":[x,y,z]}
- linear_extrude: {"profile_points":[[x,y,z],...], "height":n}
- boolean_union/difference/intersection: {"object_ids":["operation_id",...]}
  For difference, the first object is the base and later objects are cutters.
- draw_line: {"start":[x,y,z], "end":[x,y,z], "layer":null, "color":null}
- draw_circle: {"center":[x,y,z], "radius":n, "layer":null, "color":null}
- draw_arc: {"center":[x,y,z], "radius":n, "start_angle":n,
  "end_angle":n, "layer":null, "color":null}
- draw_polyline: {"points":[[x,y,z],...], "closed":false,
  "layer":null, "color":null}
- draw_rectangle: {"corner1":[x,y,z], "corner2":[x,y,z],
  "layer":null, "color":null}
- draw_text: {"position":[x,y,z], "content":"text", "height":n,
  "layer":null, "color":null}
- draw_hatch: {"boundary":[[x,y,z],...], "pattern":"SOLID", "scale":1,
  "layer":null, "color":null}
- add_dimension: {"point1":[x,y,z], "point2":[x,y,z],
  "dim_line_point":[x,y,z]}
- create_layer: {"name":"name", "color":null}
- openscad_script: {"code":"valid OpenSCAD statements"}

Prefer named primitive and boolean tools. Use openscad_script only when the
requested geometry cannot reasonably be expressed with those tools. For a hole,
make the cutter slightly taller than the base and start it slightly below the
base. For centered features, calculate the actual center coordinates.

Operation ids must be short descriptive identifiers and unique. Boolean
object_ids refer to operation ids from this plan or existing object aliases
listed in the user context. Do not invent unspecified dimensions; if a request
is materially ambiguous, use conservative defaults and explain them briefly in
the summary."""


class OllamaPlannerError(RuntimeError):
    pass


class OllamaPlanner:
    def __init__(
        self,
        model: str,
        base_url: str = "http://127.0.0.1:11434",
        timeout_seconds: int = 120,
    ):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def plan(self, request: str, existing_objects: list[str] | None = None) -> CadPlan:
        context = ", ".join(existing_objects or []) or "none"
        user_prompt = (
            f"Existing 3D object aliases: {context}\n"
            f"User request: {request}"
        )
        payload = {
            "model": self.model,
            "stream": False,
            "format": CadPlan.model_json_schema(),
            "options": {"temperature": 0},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        }
        body = json.dumps(payload).encode("utf-8")
        http_request = Request(
            f"{self.base_url}/api/chat",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(http_request, timeout=self.timeout_seconds) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise OllamaPlannerError(f"Ollama HTTP {exc.code}: {detail}") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise OllamaPlannerError(f"Could not reach Ollama at {self.base_url}: {exc}") from exc
        try:
            content = result["message"]["content"]
            return CadPlan.model_validate_json(content)
        except (KeyError, TypeError, ValueError) as exc:
            raise OllamaPlannerError(f"Ollama returned an invalid CAD plan: {exc}") from exc
