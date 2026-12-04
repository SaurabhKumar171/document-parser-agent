
import pytest

from app.tools import calculate
from app.tools import execute_tool

def test_addition():
    assert calculate(10, 5, "add") == 15


def test_subtraction():
    assert calculate(10, 5, "subtract") == 5


def test_multiplication():
    assert calculate(10, 5, "multiply") == 50


def test_division():
    assert calculate(10, 5, "divide") == 2


def test_division_by_zero():
    with pytest.raises(ValueError, match="divide by zero"):
        calculate(10, 0, "divide")


def test_invalid_operation():
    with pytest.raises(ValueError, match="Unsupported operation"):
        calculate(10, 5, "power")


def test_execute_tool_success():
    result = execute_tool(
        "calculate",
        {"a": 10, "b": 5, "operation": "multiply"}
    )

    assert result == {"ok": True, "result": 50}


def test_execute_tool_invalid_arguments():
    result = execute_tool(
        "calculate",
        {"a": 10, "b": 5, "operation": "power"}
    )

    assert result["ok"] is False
    assert "Invalid arguments" in result["error"]


def test_execute_tool_division_by_zero():
    result = execute_tool(
        "calculate",
        {"a": 10, "b": 0, "operation": "divide"}
    )

    assert result == {
        "ok": False,
        "error": "Cannot divide by zero"
    }


def test_execute_unknown_tool():
    result = execute_tool("delete_database", {})

    assert result["ok"] is False
    assert "Unknown tool" in result["error"]
