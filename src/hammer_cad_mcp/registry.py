from __future__ import annotations

from typing import Any

from hammer_cad_mcp.config import HammerConfig, load_config
from hammer_cad_mcp.controllers import EzdxfController, OpenScadController


class ControllerRegistry:
    def __init__(self, config: HammerConfig | None = None):
        self.config = config or load_config()
        output = self.config.output_directory
        self._controllers: dict[str, Any] = {}
        if self.config.backends.dxf.enabled:
            self._controllers["dxf"] = EzdxfController(
                output,
                dxf_version=self.config.backends.dxf.dxf_version,
                allow_filesystem_in_exec=self.config.scripting.allow_filesystem_in_exec,
            )
        if self.config.backends.openscad.enabled:
            self._controllers["openscad"] = OpenScadController(
                output,
                binary_path=self.config.backends.openscad.binary_path,
                render_timeout_seconds=self.config.backends.openscad.render_timeout_seconds,
            )

    def get(self, tier: str) -> Any:
        try:
            return self._controllers[tier]
        except KeyError as exc:
            raise KeyError(f"backend {tier!r} is disabled or unknown") from exc

