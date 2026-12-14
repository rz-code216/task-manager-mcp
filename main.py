"""MCP server that exposes the task manager as tools over stdio.

stdout carries the MCP protocol, so nothing here may print to it.
All logging goes to stderr.
"""

import logging
import sys
from typing import Annotated

from pydantic import Field

# Configure logging before importing anything that logs, so every message goes to stderr.
logging.basicConfig(
    stream=sys.stderr,
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

from mcp.server.fastmcp import FastMCP  # noqa: E402

import task_service  # noqa: E402

logger = logging.getLogger(__name__)

mcp = FastMCP("task-manager")


@mcp.tool()
def add_task(
    title: Annotated[
        str,
        Field(description="The task text. 1-200 characters after trimming spaces; must not be blank."),
    ],
) -> dict:
    """Create a new task and save it.

    Use this when the user wants to add, create or remember a new to-do item.
    The new task gets the next free ID and starts as not completed.

    Returns {"ok": true, "data": {"id", "title", "completed"}} with the created task,
    or {"ok": false, "error": {"code", "hint"}} if the title is invalid
    (code INVALID_INPUT) or the task file cannot be used (code STORAGE_*).
    """
    return task_service.add_task(title)


@mcp.tool()
def list_tasks(
    only_pending: Annotated[
        bool,
        Field(description="If true, return only tasks that are not completed yet."),
    ] = False,
    limit: Annotated[
        int,
        Field(description="Maximum number of tasks to return, from 1 to 20. Defaults to 20."),
    ] = 20,
    offset: Annotated[
        int,
        Field(description="Number of matching tasks to skip, for paging. Must be 0 or more."),
    ] = 0,
) -> dict:
    """List saved tasks, one page at a time.

    Use this to show the user their tasks, to find a task's ID before completing it,
    or to check what is still pending. If has_more is true, call again with
    offset increased by limit to get the next page.

    Returns {"ok": true, "data": {"tasks", "total", "limit", "offset", "has_more"}},
    where tasks is a list of {"id", "title", "completed"} and total is the number of
    matching tasks across all pages. On failure returns {"ok": false, "error": {"code", "hint"}}
    with code INVALID_INPUT or STORAGE_*.
    """
    return task_service.list_tasks(only_pending=only_pending, limit=limit, offset=offset)


@mcp.tool()
def complete_task(
    task_id: Annotated[
        int,
        Field(description="ID of the task to mark as completed. A positive integer."),
    ],
) -> dict:
    """Mark an existing task as completed and save the change.

    Use this when the user says a task is done or finished. If you do not know the
    task's ID, call list_tasks first to find it. Completing an already completed
    task succeeds and leaves it completed.

    Returns {"ok": true, "data": {"id", "title", "completed"}} with the updated task,
    or {"ok": false, "error": {"code", "hint"}} with code TASK_NOT_FOUND if no task
    has that ID, INVALID_INPUT if the ID is not a positive integer, or STORAGE_*.
    """
    return task_service.complete_task(task_id)


if __name__ == "__main__":
    logger.info("Starting task-manager MCP server over stdio")
    mcp.run(transport="stdio")
