from pathlib import Path

import pytest

from hammer_cad_mcp.config import HammerConfig
from hammer_cad_mcp.registry import ControllerRegistry


@pytest.fixture
def config(tmp_path: Path) -> HammerConfig:
    return HammerConfig.model_validate({
        "output": {"directory": str(tmp_path)},
        "nlp": {"engine": "rule_based"},
        "project_root": tmp_path,
    })


@pytest.fixture
def registry(config: HammerConfig) -> ControllerRegistry:
    return ControllerRegistry(config)
