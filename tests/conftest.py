"""Shared fixtures. Every test uses a temporary tasks file, never the real tasks.json."""

import json
import sys
from pathlib import Path

import pytest

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

import task_service  # noqa: E402


@pytest.fixture(autouse=True)
def tasks_file(tmp_path, monkeypatch):
    """Point the service at an empty temporary file location for each test."""
    path = tmp_path / "tasks.json"
    monkeypatch.setattr(task_service, "TASKS_FILE", path)
    return path


@pytest.fixture
def write_tasks(tasks_file):
    """Write a list of task dicts straight to the temporary tasks file."""

    def _write(tasks: list[dict]) -> None:
        tasks_file.write_text(json.dumps(tasks), encoding="utf-8")

    return _write
