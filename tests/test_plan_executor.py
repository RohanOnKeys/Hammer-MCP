from hammer_cad_mcp.nlp.plan_executor import PlanExecutor, normalize_plan_geometry
from hammer_cad_mcp.schemas import CadPlan
import pytest


def test_executes_multi_step_3d_plan(registry):
    plan = CadPlan.model_validate({
        "summary": "plate with hole",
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
    })
    aliases = {}
    results = PlanExecutor(registry, aliases).execute(plan)
    assert [name for name, _ in results] == ["plate", "hole", "part"]
    assert set(aliases) == {"plate", "hole", "part"}
    assert "difference()" in registry.get("openscad").script_text()


def test_normalizes_model_cutters_into_through_holes():
    plan = CadPlan.model_validate({
        "summary": "plate with hole",
        "operations": [
            {
                "id": "plate",
                "tool": "create_box",
                "args": {"size": [40, 30, 8], "position": [0, 0, 0]},
            },
            {
                "id": "hole",
                "tool": "create_cylinder",
                "args": {"radius": 3, "height": 4, "position": [8, 8, 4]},
            },
            {
                "id": "part",
                "tool": "boolean_difference",
                "args": {"object_ids": ["plate", "hole"]},
            },
        ],
    })
    normalized = normalize_plan_geometry(plan, "make a plate with a hole")
    cutter = normalized.operations[1]
    assert cutter.args["position"] == [8, 8, -1.0]
    assert cutter.args["height"] == 10.0


def test_rejects_invalid_boolean_before_mutating_geometry(registry):
    plan = CadPlan.model_validate({
        "summary": "invalid boolean",
        "operations": [
            {
                "id": "plate",
                "tool": "create_box",
                "args": {"size": [40, 30, 8], "position": [0, 0, 0]},
            },
            {
                "id": "part",
                "tool": "boolean_difference",
                "args": {"object_ids": ["plate"]},
            },
        ],
    })
    with pytest.raises(ValueError, match="at least two"):
        PlanExecutor(registry, {}).execute(plan)
    assert registry.get("openscad").objects == {}
