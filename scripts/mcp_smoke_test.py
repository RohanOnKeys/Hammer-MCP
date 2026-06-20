from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def run() -> None:
    root = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    search_paths = [root / "src"]
    for vendor in (root / ".vendor", root.parent.parent / ".vendor"):
        if vendor.is_dir():
            search_paths.append(vendor)
    if env.get("PYTHONPATH"):
        search_paths.append(Path(env["PYTHONPATH"]))
    env["PYTHONPATH"] = os.pathsep.join(str(path) for path in search_paths)
    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "hammer_cad_mcp.server"],
        cwd=root,
        env=env,
    )
    async with stdio_client(parameters) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = {tool.name for tool in tools.tools}
            required = {"draw_line", "create_box", "execute_script", "process_command"}
            if not required <= names:
                raise RuntimeError(f"missing tools: {sorted(required - names)}")
            result = await session.call_tool(
                "process_command",
                {"text": "Create a 2x3x4 box at (1, 2, 3)"},
            )
            if result.isError:
                raise RuntimeError(str(result.content))
            print(f"MCP handshake OK: {len(names)} tools; process_command succeeded")


if __name__ == "__main__":
    asyncio.run(run())
