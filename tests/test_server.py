import asyncio

from hammer_cad_mcp.server import mcp


def test_server_registers_expected_tools():
    tools = asyncio.run(mcp.list_tools())
    names = {tool.name for tool in tools}
    assert {
        "draw_line",
        "save_drawing",
        "create_box",
        "export_model",
        "execute_script",
        "process_command",
    } <= names

