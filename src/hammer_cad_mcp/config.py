from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field


class ServerConfig(BaseModel):
    name: str = "Hammer CAD MCP"
    version: str = "0.1.0"


class DxfBackendConfig(BaseModel):
    enabled: bool = True
    dxf_version: str = "R2018"


class OpenScadBackendConfig(BaseModel):
    enabled: bool = True
    binary_path: str = "openscad"
    render_timeout_seconds: int = Field(default=30, ge=1)


class IfcBackendConfig(BaseModel):
    enabled: bool = False


class BackendsConfig(BaseModel):
    dxf: DxfBackendConfig = DxfBackendConfig()
    openscad: OpenScadBackendConfig = OpenScadBackendConfig()
    ifc: IfcBackendConfig = IfcBackendConfig()


class OutputConfig(BaseModel):
    directory: str = "./output"


class NlpConfig(BaseModel):
    engine: str = "ollama"
    fallback_llm: bool = True
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3:latest"
    timeout_seconds: int = Field(default=120, ge=1)


class ScriptingConfig(BaseModel):
    allow_filesystem_in_exec: bool = False


class HammerConfig(BaseModel):
    server: ServerConfig = ServerConfig()
    backends: BackendsConfig = BackendsConfig()
    output: OutputConfig = OutputConfig()
    nlp: NlpConfig = NlpConfig()
    scripting: ScriptingConfig = ScriptingConfig()
    project_root: Path = Field(exclude=True)

    @property
    def output_directory(self) -> Path:
        path = Path(self.output.directory)
        if not path.is_absolute():
            path = self.project_root / path
        path.mkdir(parents=True, exist_ok=True)
        return path.resolve()


def find_project_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "pyproject.toml").exists():
            return parent
    return Path.cwd().resolve()


def load_config(path: str | Path | None = None) -> HammerConfig:
    root = find_project_root()
    config_path = Path(path) if path else root / "config" / "config.json"
    data = json.loads(config_path.read_text(encoding="utf-8"))
    return HammerConfig.model_validate({**data, "project_root": root})
