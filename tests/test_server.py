"""End-to-end test: start the real MCP server over stdio and call its tools.

The server files are copied to a temporary folder first, so the server
writes its tasks.json there and the real one is never touched.
"""

import asyncio
import json
import shutil
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from conftest import PROJECT_DIR

SERVER_FILES = ["main.py", "models.py", "task_service.py"]


async def _run_session(server_dir):
    params = StdioServerParameters(command=sys.executable, args=["main.py"], cwd=str(server_dir))
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            added = await session.call_tool("add_task", {"title": "From the e2e test"})
            listed = await session.call_tool("list_tasks", {})
            return tools, added, listed


def _payload(result) -> dict:
    return json.loads(result.content[0].text)


def test_server_over_stdio(tmp_path):
    for name in SERVER_FILES:
        shutil.copy(PROJECT_DIR / name, tmp_path / name)

    tools, added, listed = asyncio.run(_run_session(tmp_path))

    assert {tool.name for tool in tools.tools} == {"add_task", "list_tasks", "complete_task"}
    assert _payload(added) == {
        "ok": True,
        "data": {"id": 1, "title": "From the e2e test", "completed": False},
    }
    assert _payload(listed)["data"]["total"] == 1
    assert (tmp_path / "tasks.json").exists()
