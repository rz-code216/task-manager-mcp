"""Pydantic models for the task manager."""

from enum import Enum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

TaskId = Annotated[int, Field(gt=0)]
"""A task ID: a positive integer."""

Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
"""A task title: 1-200 characters after trimming, so whitespace-only is rejected."""

MAX_LIMIT = 20

Limit = Annotated[int, Field(ge=1, le=MAX_LIMIT)]
"""How many tasks to return in one page: 1 to MAX_LIMIT."""

Offset = Annotated[int, Field(ge=0)]
"""How many matching tasks to skip before the page starts."""


class Task(BaseModel):
    """A single task, validated on creation and on every field change."""

    model_config = ConfigDict(strict=True, validate_assignment=True)

    id: TaskId
    title: Title
    completed: bool = False


class ErrorCode(str, Enum):
    """Error codes returned in {"ok": false, "error": {"code", "hint"}}."""

    INVALID_INPUT = "INVALID_INPUT"
    TASK_NOT_FOUND = "TASK_NOT_FOUND"
    STORAGE_READ_FAILED = "STORAGE_READ_FAILED"
    STORAGE_CORRUPTED = "STORAGE_CORRUPTED"
    STORAGE_WRITE_FAILED = "STORAGE_WRITE_FAILED"
    INTERNAL_ERROR = "INTERNAL_ERROR"
