import json
from pathlib import Path

from hammer_cad_mcp.controllers.dxf_controller import EzdxfController
from hammer_cad_mcp.controllers.openscad_controller import OpenScadController


def test_dxf_script_dry_run_and_execution(tmp_path: Path):
    controller = EzdxfController(tmp_path)
    code = "msp.add_circle((1, 2), radius=3)"
    assert controller.execute_script(code, dry_run=True).success
    assert len(controller.msp) == 0
    assert controller.execute_script(code).success
    assert len(controller.msp) == 1


def test_dxf_script_blocks_imports(tmp_path: Path):
    controller = EzdxfController(tmp_path)
    result = controller.execute_script("import os\nos.remove('anything')")
    assert not result.success
    assert "not allowed" in result.message


def test_openscad_script_and_audit_log(tmp_path: Path):
    controller = OpenScadController(tmp_path)
    assert controller.execute_script("cube([1, 2, 3]);", dry_run=True).success
    assert "cube" not in controller.script_text()
    assert controller.execute_script("cube([1, 2, 3]);").success
    assert "cube([1, 2, 3]);" in controller.script_text()
    records = [
        json.loads(line)
        for line in (tmp_path / "script-audit.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(records) == 4
    assert [record["stage"] for record in records] == [
        "attempt", "result", "attempt", "result"
    ]
