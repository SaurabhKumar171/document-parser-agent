
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError


class CalculateInput(BaseModel):
    """Validate arguments before executing the calculator."""

    model_config = ConfigDict(extra="forbid")

    a: float
    b: float
    operation: Literal["add", "subtract", "multiply", "divide"]


def calculate(a: float, b: float, operation: str) -> float:
    """Perform a basic mathematical calculation."""

    if operation == "add":
        return a + b

    if operation == "subtract":
        return a - b

    if operation == "multiply":
        return a * b

    if operation == "divide":
        if b == 0:
            raise ValueError("Cannot divide by zero")
        return a / b

    raise ValueError(f"Unsupported operation: {operation}")


def execute_tool(name: str, arguments: dict) -> dict:
    """Validate and safely execute an approved tool."""

    if name != "calculate":
        return {
            "ok": False,
            "error": f"Unknown tool: {name}"
        }

    try:
        validated = CalculateInput.model_validate(arguments)
        result = calculate(**validated.model_dump())

        return {
            "ok": True,
            "result": result
        }

    except ValidationError as error:
        details = [
            f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
            for item in error.errors()
        ]

        return {
            "ok": False,
            "error": "Invalid arguments: " + "; ".join(details)
        }

    except ValueError as error:
        return {
            "ok": False,
            "error": str(error)
        }
