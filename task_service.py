"""Task service: simple task storage backed by tasks.json.

Every public function returns a result dict instead of raising:
    success: {"ok": True, "data": ...}
    failure: {"ok": False, "error": {"code": "...", "hint": "..."}}
"""

import functools
import inspect
import logging
import sys
from pathlib import Path
from typing import Callable

from pydantic import ConfigDict, TypeAdapter, ValidationError, validate_call

from models import MAX_LIMIT, ErrorCode, Limit, Offset, Task, TaskId, Title

# Log to stderr only, so stdout stays free for program output.
# basicConfig does nothing if logging was already configured elsewhere.
logging.basicConfig(
    stream=sys.stderr,
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

TASKS_FILE = Path(__file__).parent / "tasks.json"

_task_list = TypeAdapter(list[Task])


class TaskNotFoundError(LookupError):
    """Raised when no task has the requested ID."""


class StorageError(Exception):
    """Raised when tasks.json cannot be read, parsed or written."""

    def __init__(self, code: ErrorCode, hint: str) -> None:
        super().__init__(hint)
        self.code = code
        self.hint = hint


def _ok(data: object) -> dict:
    """Build a success result."""
    return {"ok": True, "data": data}


def _error(code: ErrorCode, hint: str) -> dict:
    """Build an error result."""
    return {"ok": False, "error": {"code": code.value, "hint": hint}}


def _describe_validation_error(error: ValidationError, arg_names: list[str] | None = None) -> str:
    """Turn a Pydantic error into one readable line, e.g. 'title: String should ...'.

    arg_names maps positional arguments (reported by index) back to their names.
    """
    parts = []
    for detail in error.errors():
        loc = list(detail["loc"])
        if arg_names and loc and isinstance(loc[0], int) and loc[0] < len(arg_names):
            loc[0] = arg_names[loc[0]]
        field = ".".join(str(part) for part in loc) or "input"
        parts.append(f"{field}: {detail['msg']}")
    return "; ".join(parts)


def _returns_result(func: Callable[..., object]) -> Callable[..., dict]:
    """Wrap a function so it returns a success or error result instead of raising."""

    arg_names = list(inspect.signature(func).parameters)

    @functools.wraps(func)
    def wrapper(*args: object, **kwargs: object) -> dict:
        try:
            return _ok(func(*args, **kwargs))
        except ValidationError as e:
            hint = _describe_validation_error(e, arg_names)
            logger.warning("%s: invalid input: %s", func.__name__, hint)
            return _error(ErrorCode.INVALID_INPUT, hint)
        except TaskNotFoundError as e:
            logger.warning("%s: %s", func.__name__, e)
            return _error(ErrorCode.TASK_NOT_FOUND, f"{e}. Call list_tasks to see existing IDs.")
        except StorageError as e:
            logger.error("%s: %s", func.__name__, e.hint)
            return _error(e.code, e.hint)
        except Exception:
            logger.exception("%s: unexpected error", func.__name__)
            return _error(ErrorCode.INTERNAL_ERROR, "Something unexpected went wrong. Check the logs.")

    return wrapper


def _load_tasks() -> list[Task]:
    """Load and validate all tasks from tasks.json."""
    if not TASKS_FILE.exists():
        return []
    try:
        raw = TASKS_FILE.read_bytes()
    except OSError as e:
        raise StorageError(ErrorCode.STORAGE_READ_FAILED, f"Could not read {TASKS_FILE.name}: {e.strerror or e}") from e
    try:
        return _task_list.validate_json(raw)
    except ValidationError as e:
        raise StorageError(
            ErrorCode.STORAGE_CORRUPTED,
            f"{TASKS_FILE.name} contains invalid data ({_describe_validation_error(e)}). "
            "Fix the file or reset it to [].",
        ) from e


def _save_tasks(tasks: list[Task]) -> None:
    """Validate all tasks and save them to tasks.json."""
    try:
        TASKS_FILE.write_bytes(_task_list.dump_json(tasks, indent=4))
    except OSError as e:
        raise StorageError(ErrorCode.STORAGE_WRITE_FAILED, f"Could not write {TASKS_FILE.name}: {e.strerror or e}") from e


@_returns_result
@validate_call(config=ConfigDict(strict=True))
def add_task(title: Title) -> dict:
    """Create a new task with a unique ID, save it, and return it."""
    tasks = _load_tasks()
    new_id = max((task.id for task in tasks), default=0) + 1
    task = Task(id=new_id, title=title)
    tasks.append(task)
    _save_tasks(tasks)
    logger.info("Added task %d", task.id)
    return task.model_dump()


@_returns_result
@validate_call(config=ConfigDict(strict=True))
def list_tasks(only_pending: bool = False, limit: Limit = MAX_LIMIT, offset: Offset = 0) -> dict:
    """Return one page of tasks (only incomplete ones if only_pending is True).

    The data holds the page of tasks, the total number of matching tasks,
    and has_more, which is True when tasks remain after this page.
    """
    tasks = _load_tasks()
    if only_pending:
        tasks = [task for task in tasks if not task.completed]
    page = tasks[offset : offset + limit]
    return {
        "tasks": [task.model_dump() for task in page],
        "total": len(tasks),
        "limit": limit,
        "offset": offset,
        "has_more": offset + len(page) < len(tasks),
    }


@_returns_result
@validate_call(config=ConfigDict(strict=True))
def complete_task(task_id: TaskId) -> dict:
    """Mark the task with the given ID as completed, save, and return it."""
    tasks = _load_tasks()
    for task in tasks:
        if task.id == task_id:
            task.completed = True
            _save_tasks(tasks)
            logger.info("Completed task %d", task.id)
            return task.model_dump()
    raise TaskNotFoundError(f"Task with id {task_id} not found")
