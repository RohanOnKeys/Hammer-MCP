import json
from io import BytesIO

from hammer_cad_mcp.nlp.ollama_planner import OllamaPlanner


class FakeResponse:
    def __init__(self, payload: dict):
        self.payload = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self):
        return self.payload


def test_ollama_planner_requests_and_validates_structured_plan(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["body"] = json.loads(request.data)
        captured["timeout"] = timeout
        plan = {
            "summary": "A plate with a centered hole",
            "operations": [
                {
                    "id": "plate",
                    "tool": "create_box",
                    "args": {"size": [40, 30, 12], "position": [0, 0, 0]},
                },
                {
                    "id": "hole",
                    "tool": "create_cylinder",
                    "args": {"radius": 6, "height": 14, "position": [20, 15, -1]},
                },
                {
                    "id": "part",
                    "tool": "boolean_difference",
                    "args": {"object_ids": ["plate", "hole"]},
                },
            ],
        }
        return FakeResponse({"message": {"content": json.dumps(plan)}})

    monkeypatch.setattr("hammer_cad_mcp.nlp.ollama_planner.urlopen", fake_urlopen)
    planner = OllamaPlanner("llama3:latest", timeout_seconds=42)
    result = planner.plan("make a plate with a hole")
    assert result.operations[-1].tool == "boolean_difference"
    assert captured["body"]["model"] == "llama3:latest"
    assert captured["body"]["format"]["title"] == "CadPlan"
    assert captured["timeout"] == 42

