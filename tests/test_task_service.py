"""Tests for task_service: success cases, input checks, paging and error codes."""

import json
from pathlib import Path

import pytest

import task_service as ts


def error_code(result: dict) -> str:
    """Return the error code of a failed result, failing the test if it succeeded."""
    assert result["ok"] is False, result
    return result["error"]["code"]


# --- add_task ---------------------------------------------------------------


def test_add_task_creates_first_task():
    result = ts.add_task("Buy milk")
    assert result == {"ok": True, "data": {"id": 1, "title": "Buy milk", "completed": False}}


def test_add_task_saves_to_file(tasks_file):
    ts.add_task("Buy milk")
    saved = json.loads(tasks_file.read_text(encoding="utf-8"))
    assert saved == [{"id": 1, "title": "Buy milk", "completed": False}]


def test_add_task_uses_next_id_after_highest(write_tasks):
    write_tasks([
        {"id": 1, "title": "a", "completed": False},
        {"id": 3, "title": "b", "completed": True},
    ])
    assert ts.add_task("c")["data"]["id"] == 4


def test_add_task_trims_spaces():
    assert ts.add_task("  Buy milk  ")["data"]["title"] == "Buy milk"


def test_add_task_accepts_200_characters():
    assert ts.add_task("x" * 200)["ok"] is True


@pytest.mark.parametrize("title", ["", "   ", "x" * 201])
def test_add_task_rejects_bad_title(title, tasks_file):
    result = ts.add_task(title)
    assert error_code(result) == "INVALID_INPUT"
    assert "title" in result["error"]["hint"]
    assert not tasks_file.exists()


def test_add_task_rejects_non_string():
    assert error_code(ts.add_task(123)) == "INVALID_INPUT"


# --- list_tasks -------------------------------------------------------------


def test_list_tasks_with_no_file():
    result = ts.list_tasks()
    assert result == {
        "ok": True,
        "data": {"tasks": [], "total": 0, "limit": 20, "offset": 0, "has_more": False},
    }


def test_list_tasks_only_pending(write_tasks):
    write_tasks([
        {"id": 1, "title": "done", "completed": True},
        {"id": 2, "title": "open", "completed": False},
    ])
    data = ts.list_tasks(only_pending=True)["data"]
    assert [task["id"] for task in data["tasks"]] == [2]
    assert data["total"] == 1


def test_list_tasks_paging(write_tasks):
    write_tasks([{"id": i, "title": f"t{i}", "completed": False} for i in range(1, 26)])

    first = ts.list_tasks()["data"]
    assert len(first["tasks"]) == 20
    assert first["total"] == 25
    assert first["has_more"] is True

    second = ts.list_tasks(offset=20)["data"]
    assert [task["id"] for task in second["tasks"]] == [21, 22, 23, 24, 25]
    assert second["has_more"] is False


@pytest.mark.parametrize("kwargs", [{"limit": 0}, {"limit": 21}, {"offset": -1}, {"limit": "5"}])
def test_list_tasks_rejects_bad_paging(kwargs):
    assert error_code(ts.list_tasks(**kwargs)) == "INVALID_INPUT"


# --- complete_task ----------------------------------------------------------


def test_complete_task_marks_done_and_saves(write_tasks, tasks_file):
    write_tasks([{"id": 1, "title": "a", "completed": False}])

    result = ts.complete_task(1)

    assert result == {"ok": True, "data": {"id": 1, "title": "a", "completed": True}}
    saved = json.loads(tasks_file.read_text(encoding="utf-8"))
    assert saved[0]["completed"] is True


def test_complete_task_twice_succeeds(write_tasks):
    write_tasks([{"id": 1, "title": "a", "completed": True}])
    assert ts.complete_task(1)["data"]["completed"] is True


def test_complete_task_unknown_id(write_tasks):
    write_tasks([{"id": 1, "title": "a", "completed": False}])
    result = ts.complete_task(99)
    assert error_code(result) == "TASK_NOT_FOUND"
    assert "list_tasks" in result["error"]["hint"]


@pytest.mark.parametrize("task_id", [0, -1, "1"])
def test_complete_task_rejects_bad_id(task_id):
    assert error_code(ts.complete_task(task_id)) == "INVALID_INPUT"


# --- storage errors ---------------------------------------------------------


@pytest.mark.parametrize("content", [
    "not json",
    '{"id": 1}',
    '[{"id": -1, "title": "a", "completed": false}]',
    '[{"id": 1, "completed": false}]',
])
def test_corrupted_file(tasks_file, content):
    tasks_file.write_text(content, encoding="utf-8")
    result = ts.list_tasks()
    assert error_code(result) == "STORAGE_CORRUPTED"
    assert "reset it to []" in result["error"]["hint"]


def test_read_failure(monkeypatch, write_tasks):
    write_tasks([])

    def fail(self):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(Path, "read_bytes", fail)
    assert error_code(ts.list_tasks()) == "STORAGE_READ_FAILED"


def test_write_failure(monkeypatch):
    def fail(self, data):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(Path, "write_bytes", fail)
    assert error_code(ts.add_task("a")) == "STORAGE_WRITE_FAILED"


def test_unexpected_error_hides_details(monkeypatch):
    def boom():
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(ts, "_load_tasks", boom)
    result = ts.list_tasks()
    assert error_code(result) == "INTERNAL_ERROR"
    assert "secret" not in result["error"]["hint"]


# --- response format --------------------------------------------------------


def test_error_code_is_plain_string_in_json():
    result = ts.complete_task(99)
    assert json.loads(json.dumps(result))["error"]["code"] == "TASK_NOT_FOUND"
    assert type(result["error"]["code"]) is str


@pytest.mark.parametrize("call", [
    lambda: ts.add_task("a"),
    lambda: ts.add_task(""),
    lambda: ts.list_tasks(),
    lambda: ts.complete_task(99),
])
def test_result_shape(call):
    result = call()
    if result["ok"]:
        assert set(result) == {"ok", "data"}
    else:
        assert set(result) == {"ok", "error"}
        assert set(result["error"]) == {"code", "hint"}
