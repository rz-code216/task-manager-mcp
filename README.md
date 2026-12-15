# task-manager-mcp

A small [MCP](https://modelcontextprotocol.io) server for managing a to-do list. It runs over stdio and stores tasks in a local `tasks.json` file.

## Tools

| Tool | Parameters | Description |
|---|---|---|
| `add_task` | `title` (1-200 characters) | Create a new task |
| `list_tasks` | `only_pending` (default `false`), `limit` (1-20, default 20), `offset` (default 0) | List tasks, one page at a time |
| `complete_task` | `task_id` (positive integer) | Mark a task as completed |

Every tool returns `{"ok": true, "data": ...}` on success, or `{"ok": false, "error": {"code", "hint"}}` on failure.

## Installation

Requires Python 3.10 or newer.

```bash
pip install -r requirements.txt
```

## Usage

The included `.mcp.json` registers the server for MCP clients that read project configuration, such as Claude Code:

```json
{
  "mcpServers": {
    "task-manager": {
      "type": "stdio",
      "command": "python",
      "args": ["main.py"]
    }
  }
}
```

Start your client from the project folder. For other clients, use the full path to `main.py` in `args`.

## Project structure

- `main.py` - MCP server and tool definitions
- `task_service.py` - task logic and storage
- `models.py` - Pydantic models, validation and error codes
- `tests/` - pytest tests

## Running tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The tests use a temporary tasks file, so they never change your `tasks.json`. `tests/test_server.py` starts the real server over stdio and calls its tools.
